import os
import math
import time
from dataclasses import dataclass
from typing import Optional
import torch
import torchxrayvision as xrv

from ..core.config import settings
from .preprocessing import PreprocessResult
from .secondary_models import SecondaryModelService, RESNET_ID, EFFICIENTNET_ID
from .model_agreement import build_model_evidence


TARGET_PATHOLOGIES = [
    ("Pneumothorax", "Pneumothorax"),
    ("Effusion", "Pleural Effusion"),
    ("Edema", "Edema"),
    ("Lung Opacity", "Lung Opacity"),
    ("Cardiomegaly", "Cardiomegaly"),
    ("Consolidation", "Consolidation"),
]


@dataclass
class InferenceOutput:
    status: str  # available | unavailable | error
    model_name: str
    model_version: str
    device: str
    pneumothorax_score: Optional[float]
    pathology_scores: dict[str, float]
    calibrated: bool
    latency_ms: Optional[float]
    embedding: Optional[torch.Tensor]
    error_message: Optional[str] = None


class VigilModelService:
    def __init__(self) -> None:
        self.model: Optional[torch.nn.Module] = None
        self.device: str = "cpu"
        self.weights_name: str = settings.VIGIL_MODEL_WEIGHTS
        self.model_version: str = f"torchxrayvision-{xrv.__version__}:{self.weights_name}"
        self.loaded: bool = False
        self.load_error: Optional[str] = None
        self.pathologies: list[str] = []
        self.secondary_models = []
        if settings.VIGIL_SECONDARY_RESNET:
            self.secondary_models.append(SecondaryModelService(RESNET_ID, cache_dir=settings.VIGIL_WEIGHTS_DIR))
        if settings.VIGIL_EFFICIENTNET_CHECKPOINT is not None:
            self.secondary_models.append(SecondaryModelService(EFFICIENTNET_ID, settings.VIGIL_EFFICIENTNET_CHECKPOINT))


    def available_devices(self) -> dict[str, bool]:
        mps_ok = bool(getattr(torch.backends, "mps", None) and torch.backends.mps.is_available())
        cuda_ok = bool(torch.cuda.is_available())
        return {"cuda": cuda_ok, "mps": mps_ok, "cpu": True}

    def _select_device(self) -> str:
        devs = self.available_devices()
        if devs["cuda"]:
            return "cuda"
        if devs["mps"]:
            return "mps"
        return "cpu"

    def load(self) -> None:
        if self.loaded and self.model is not None:
            return
        os.environ["TORCH_HOME"] = str(settings.VIGIL_WEIGHTS_DIR)
        chosen = self._select_device()
        try:
            model = xrv.models.DenseNet(weights=self.weights_name)
            if getattr(model, "op_threshs", None) is None:
                raise ValueError("Primary checkpoint must expose operating-point thresholds")
            model.eval()
            # Verify forward pass on chosen device; fall back to CPU if MPS/CUDA fails
            for candidate in ([chosen, "cpu"] if chosen != "cpu" else ["cpu"]):
                try:
                    model = model.to(candidate)
                    dummy = torch.zeros((1, 1, 224, 224), device=candidate, dtype=torch.float32)
                    with torch.no_grad():
                        _ = model(dummy)
                    self.device = candidate
                    break
                except Exception:
                    if candidate == "cpu":
                        raise
            self.model = model
            self.pathologies = [str(p) for p in getattr(model, "pathologies", [])]
            self.loaded = True
            self.load_error = None
            for secondary in self.secondary_models:
                secondary.load(self.device)
        except Exception as exc:
            self.model = None
            self.loaded = False
            self.load_error = f"Failed to load {self.weights_name}: {exc}"

    def ensure_loaded(self) -> bool:
        if not self.loaded:
            self.load()
        return self.loaded and self.model is not None

    def predict(self, prep: PreprocessResult) -> InferenceOutput:
        if not self.ensure_loaded():
            return InferenceOutput(
                status="unavailable",
                model_name=self.weights_name,
                model_version=self.model_version,
                device=self.device,
                pneumothorax_score=None,
                pathology_scores={},
                calibrated=False,
                latency_ms=None,
                embedding=None,
                error_message=self.load_error or "Model weights unavailable.",
            )

        assert self.model is not None
        t0 = time.perf_counter()
        try:
            x = prep.tensor.to(self.device)
            with torch.no_grad():
                # TorchXRayVision DenseNet.forward already applies op_threshs / sigmoid
                # when op_threshs is set, returning scores in [0, 1]. Do NOT apply sigmoid twice.
                out = self.model(x)
                feats = self.model.features(x)
                pooled = torch.nn.functional.adaptive_avg_pool2d(
                    torch.nn.functional.relu(feats, inplace=False), (1, 1)
                ).flatten(1)

            latency_ms = round((time.perf_counter() - t0) * 1000.0, 2)
            probs = out[0].detach().cpu().numpy()

            scores: dict[str, float] = {}
            for raw_name, display_name in TARGET_PATHOLOGIES:
                if raw_name in self.pathologies:
                    idx = self.pathologies.index(raw_name)
                    val = float(probs[idx])
                    if math.isfinite(val) and 0 <= val <= 1:
                        scores[display_name] = round(val, 4)

            pneumo = scores.get("Pneumothorax")
            if pneumo is None:
                raise ValueError("Primary pneumothorax score unavailable")
            return InferenceOutput(
                status="available",
                model_name=self.weights_name,
                model_version=self.model_version,
                device=self.device,
                pneumothorax_score=pneumo,
                pathology_scores=scores,
                calibrated=False,
                latency_ms=latency_ms,
                embedding=pooled[0].detach().cpu(),
                error_message=None,
            )
        except Exception as exc:
            return InferenceOutput(
                status="error",
                model_name=self.weights_name,
                model_version=self.model_version,
                device=self.device,
                pneumothorax_score=None,
                pathology_scores={},
                calibrated=False,
                latency_ms=None,
                embedding=None,
                error_message=f"Inference failed: {exc}",
            )


    def compare(self, image, primary: InferenceOutput) -> dict:
        results = [model.predict(image) for model in self.secondary_models]
        primary_result = {"name": self.weights_name, "checkpoint": self.model_version,
                          "device": primary.device, "status": primary.status,
                          "scores": primary.pathology_scores, "error": primary.error_message}
        return build_model_evidence(primary_result, results,
                                    settings.VIGIL_FLAG_THRESHOLD, settings.VIGIL_MODEL_DISAGREEMENT)


model_service = VigilModelService()
