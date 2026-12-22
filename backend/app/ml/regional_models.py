"""Local, explicitly trained region checkpoints. No automatic weight downloads."""
from functools import lru_cache
from time import perf_counter
from pathlib import Path
import torch
from PIL import Image, ImageOps
from torchvision import models, transforms
from ..core.config import settings
from .region_policy import REGIONS, checkpoint_classes

_transform = transforms.Compose([
    transforms.ToTensor(),
    transforms.Normalize([.485, .456, .406], [.229, .224, .225]),
])


def preprocess(image):
    image = ImageOps.exif_transpose(image).convert("L").convert("RGB")
    return _transform(ImageOps.pad(image, (224, 224), color=(0, 0, 0)))


def checkpoint_path(region):
    if region not in (*REGIONS, "anatomy"):
        raise ValueError("Invalid region")
    return settings.VIGIL_WEIGHTS_DIR / "regional" / f"{region}.pt"


def build_model(num_classes, pretrained=False):
    model = models.resnet18(weights=models.ResNet18_Weights.DEFAULT if pretrained else None)
    model.fc = torch.nn.Linear(model.fc.in_features, num_classes)
    return model


@lru_cache(maxsize=2)
def _load(path, revision, task, region):
    checkpoint = torch.load(path, map_location="cpu", weights_only=True)
    meta = checkpoint["metadata"]
    classes = checkpoint_classes(meta, task, region)
    model = build_model(len(classes))
    model.load_state_dict(checkpoint["state_dict"], strict=True)
    model.eval()
    return model, classes, meta


_status = {}


def _revision(path):
    s = path.stat()
    return (s.st_mtime_ns, s.st_size)


def predict(image, region):
    path = checkpoint_path(region)
    if not path.is_file():
        return {"status": "unavailable", "message": f"No trained checkpoint installed for {region}.", "scores": {}}
    task = "anatomy" if region == "anatomy" else "abnormality"
    started = perf_counter()
    revision = None
    try:
        revision = _revision(path)
        model, classes, meta = _load(str(path), revision, task, region)
        with torch.inference_mode():
            scores = torch.softmax(model(preprocess(image).unsqueeze(0)), dim=1)[0]
        if not torch.isfinite(scores).all():
            raise ValueError("Non-finite inference scores.")
        _status[str(path)] = (revision, "verified and used")
        return {"status": "available", "message": None, "scores": dict(zip(classes, scores.tolist())),
                "dataset": meta["dataset"], "license": meta["license"],
                "latency_ms": round((perf_counter() - started) * 1000, 2),
                "version": str(meta.get("model_version", "regional-v1"))[:64]}
    except Exception as exc:
        if revision is not None:
            _status[str(path)] = (revision, "error")
        return {"status": "error", "message": f"Checkpoint/inference failed ({type(exc).__name__}); manual review required.", "scores": {}}


def statuses():
    out = []
    for region in ("anatomy", *REGIONS):
        path = checkpoint_path(region)
        state = "missing checkpoint"
        try:
            revision = _revision(path)
            previous = _status.get(str(path))
            state = previous[1] if previous and previous[0] == revision else "present; not verified"
        except OSError:
            pass
        out.append({"region": region, "status": state})
    return out
