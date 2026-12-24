"""Independent radiograph classifiers with explicit missing-weight and error states."""
from pathlib import Path
import torch
import torchxrayvision as xrv
from PIL import Image
from torchvision import models, transforms

from .model_agreement import FINDINGS, valid_score
from .preprocessing import preprocess_radiograph

RESNET_ID = "resnet50-res512-all"
EFFICIENTNET_ID = "efficientnet_b0-vigil-three-findings-v1"


def efficientnet_transform():
    # Same transform used during training and inference: square center crop first.
    return transforms.Compose([
        transforms.Grayscale(num_output_channels=3),
        transforms.Lambda(lambda im: transforms.functional.center_crop(im, min(im.size))),
        transforms.Resize((224, 224), antialias=True),
        transforms.ToTensor(),
        transforms.Normalize([0.485, 0.456, 0.406], [0.229, 0.224, 0.225]),
    ])


def create_efficientnet(pretrained=False):
    model = models.efficientnet_b0(weights=models.EfficientNet_B0_Weights.DEFAULT if pretrained else None)
    model.classifier[1] = torch.nn.Linear(model.classifier[1].in_features, len(FINDINGS))
    return model


class SecondaryModelService:
    def __init__(self, name, checkpoint=None, cache_dir=None):
        self.name = name
        self.checkpoint = Path(checkpoint) if checkpoint else None
        self.cache_dir = cache_dir
        self.model = None
        self.device = "cpu"
        self.error = None
        self.version = f"torchxrayvision-{xrv.__version__}:{RESNET_ID}" if name == RESNET_ID else EFFICIENTNET_ID

    def load(self, preferred_device):
        if self.model is not None:
            return
        try:
            if self.name == RESNET_ID:
                # XRV applies its operating point normalization when available.
                model = xrv.models.ResNet(weights=RESNET_ID, cache_dir=str(self.cache_dir))
                if getattr(model, "op_threshs", None) is None:
                    raise ValueError("Operating-point thresholds unavailable")
                if not {"Pneumothorax", "Effusion", "Edema"}.issubset(model.pathologies):
                    raise ValueError("Checkpoint does not expose all required findings")
            else:
                if not self.checkpoint or not self.checkpoint.is_file():
                    raise FileNotFoundError("Trained EfficientNet checkpoint not installed")
                payload = torch.load(self.checkpoint, map_location="cpu", weights_only=True)
                if (payload.get("architecture") != EFFICIENTNET_ID
                        or tuple(payload.get("findings", [])) != FINDINGS
                        or payload.get("trained") is not True):
                    raise ValueError("Incompatible or untrained EfficientNet checkpoint")
                model = create_efficientnet()
                model.load_state_dict(payload["state_dict"], strict=True)
                import hashlib
                self.version = EFFICIENTNET_ID + ":" + hashlib.sha256(self.checkpoint.read_bytes()).hexdigest()[:12]
            model.eval()
            for candidate in dict.fromkeys((preferred_device, "cpu")):
                try:
                    model.to(candidate)
                    dummy_shape = (1, 1, 512, 512) if self.name == RESNET_ID else (1, 3, 224, 224)
                    with torch.inference_mode():
                        output = model(torch.zeros(dummy_shape, device=candidate))
                    if not torch.isfinite(output).all():
                        raise ValueError("Nonfinite model output")
                    self.device, self.model, self.error = candidate, model, None
                    return
                except Exception:
                    if candidate == "cpu":
                        raise
        except Exception as exc:
            self.model = None
            self.error = type(exc).__name__ + ": model unavailable; check checkpoint and device"

    def predict(self, image: Image.Image):
        result = {"name": self.name, "checkpoint": self.version, "device": self.device,
                  "status": "unavailable", "scores": {}, "error": self.error}
        if self.model is None:
            return result
        try:
            with torch.inference_mode():
                if self.name == RESNET_ID:
                    tensor = preprocess_radiograph(image, 512).tensor.to(self.device)
                    output = self.model(tensor)[0].cpu().tolist()
                    logits = self.model.model(tensor)[0].cpu().tolist()
                    pairs = zip(("Pneumothorax", "Pleural Effusion", "Edema"),
                                ("Pneumothorax", "Effusion", "Edema"))
                    scores = {label: output[self.model.pathologies.index(raw)] for label, raw in pairs}
                    pneumo_logit = float(logits[self.model.pathologies.index("Pneumothorax")])
                else:
                    tensor = efficientnet_transform()(image).unsqueeze(0).to(self.device)
                    scores = dict(zip(FINDINGS, torch.sigmoid(self.model(tensor)[0]).cpu().tolist()))
                    pneumo_logit = None
            if not all(valid_score(val) for val in scores.values()):
                raise ValueError("Invalid model score")
            result.update(
                status="available",
                scores={k: round(v, 4) for k, v in scores.items()},
                pneumothorax_logit=round(pneumo_logit, 6) if pneumo_logit is not None else None,
                error=None,
            )
        except Exception as exc:
            result.update(status="error", error=type(exc).__name__ + ": inference failed")
        return result
