from dataclasses import dataclass
import numpy as np
from PIL import Image
import torch
import torchxrayvision as xrv


@dataclass
class PreprocessResult:
    tensor: torch.Tensor  # shape (1, 1, 224, 224)
    orig_width: int
    orig_height: int
    crop_top: int
    crop_left: int
    crop_side: int
    normalized_crop: np.ndarray  # shape (1, 224, 224) float32 in [-1024, 1024]


def preprocess_radiograph(pil_gray: Image.Image, target_size: int = 224) -> PreprocessResult:
    """
    Reproduce TorchXRayVision's documented preprocessing pipeline while
    preserving the exact center-crop coordinates for Grad-CAM alignment.
    """
    gray = pil_gray.convert("L")
    arr = np.asarray(gray, dtype=np.float32)  # (H, W) in [0, 255]
    orig_h, orig_w = arr.shape

    side = min(orig_h, orig_w)
    top = (orig_h - side) // 2
    left = (orig_w - side) // 2
    cropped = arr[top : top + side, left : left + side]

    # Resize cropped square to target_size x target_size using bilinear interpolation
    crop_pil = Image.fromarray(cropped.astype(np.uint8), mode="L")
    resized_pil = crop_pil.resize((target_size, target_size), Image.Resampling.BILINEAR)
    resized = np.asarray(resized_pil, dtype=np.float32)

    # TorchXRayVision normalization: [0, 255] -> [-1024, 1024]
    norm = xrv.datasets.normalize(resized, 255)
    norm_chw = norm[None, :, :]  # (1, 224, 224)
    tensor = torch.from_numpy(norm_chw).unsqueeze(0).float()  # (1, 1, 224, 224)

    return PreprocessResult(
        tensor=tensor,
        orig_width=orig_w,
        orig_height=orig_h,
        crop_top=top,
        crop_left=left,
        crop_side=side,
        normalized_crop=norm_chw,
    )
