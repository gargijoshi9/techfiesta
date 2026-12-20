from typing import Optional
import cv2
import numpy as np
from PIL import Image
import torch
import torch.nn.functional as F

from .inference import VigilModelService
from .preprocessing import PreprocessResult


def generate_gradcam_overlay(
    service: VigilModelService,
    pil_gray: Image.Image,
    prep: PreprocessResult,
    target_finding: str = "Pneumothorax",
    alpha: float = 0.50,
) -> tuple[Optional[Image.Image], str]:
    """
    Generate a genuine class-specific Grad-CAM overlay aligned to the original
    radiograph coordinates using DenseNet121's final convolutional feature map
    and pre-sigmoid classifier logit. Returns (overlay_pil, status).
    """
    if not service.ensure_loaded() or service.model is None:
        return None, "unavailable"
    if target_finding not in service.pathologies:
        return None, "unavailable"

    model = service.model
    target_idx = service.pathologies.index(target_finding)

    try:
        x = prep.tensor.to(service.device).requires_grad_(True)
        model.zero_grad(set_to_none=True)

        feats = model.features(x)
        act_tensor = F.relu(feats, inplace=False)
        act_tensor.retain_grad()
        pooled = F.adaptive_avg_pool2d(act_tensor, (1, 1)).flatten(1)
        logits = model.classifier(pooled)

        score = logits[0, target_idx]
        if torch.isnan(score):
            return None, "unavailable"
        score.backward()

        if act_tensor.grad is None:
            return None, "unavailable"

        act = act_tensor[0].detach().cpu().numpy()       # (C, H_f, W_f)
        grad = act_tensor.grad[0].detach().cpu().numpy()  # (C, H_f, W_f)

        weights = np.mean(grad, axis=(1, 2))  # (C,)
        cam = np.zeros(act.shape[1:], dtype=np.float32)
        for i, w in enumerate(weights):
            cam += w * act[i]

        # Keep the magnitude of both positive and negative class contributions.
        # Some valid inputs have only negative contributions; ReLU alone erased
        # those maps and marked the heatmap unavailable for most examinations.
        cam = np.abs(cam)
        max_val = float(np.max(cam))
        if max_val <= 1e-8:
            return None, "unavailable"

        cam_norm = cam / max_val  # [0, 1]

        # Resize CAM to the exact center-cropped square in original image space
        side = prep.crop_side
        cam_crop = cv2.resize(cam_norm, (side, side), interpolation=cv2.INTER_CUBIC)
        cam_crop = np.clip(cam_crop, 0.0, 1.0)

        # Place into full original image coordinates (H, W)
        full_cam = np.zeros((prep.orig_height, prep.orig_width), dtype=np.float32)
        full_cam[
            prep.crop_top : prep.crop_top + side,
            prep.crop_left : prep.crop_left + side,
        ] = cam_crop

        heat_u8 = np.uint8(255 * full_cam)
        colored_bgr = cv2.applyColorMap(heat_u8, cv2.COLORMAP_INFERNO)
        colored_rgb = cv2.cvtColor(colored_bgr, cv2.COLOR_BGR2RGB)

        alpha_chan = np.uint8(255 * np.clip(full_cam * (alpha * 1.8), 0.0, 0.85))
        rgba = np.dstack([colored_rgb, alpha_chan])
        overlay = Image.fromarray(rgba, mode="RGBA")
        return overlay, "available"
    except Exception:
        return None, "error"
    finally:
        model.zero_grad(set_to_none=True)
