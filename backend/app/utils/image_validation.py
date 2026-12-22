import hashlib
import io
from dataclasses import dataclass
import numpy as np
from PIL import Image, ImageOps, UnidentifiedImageError

from ..core.config import settings


ALLOWED_FORMATS = {"PNG", "JPEG"}


@dataclass
class ValidatedImage:
    pil_image: Image.Image
    image_format: str
    width: int
    height: int
    image_hash: str
    contrast_std: float
    quality_warnings: list[str]


class ImageValidationError(Exception):
    def __init__(self, status_code: int, detail: str):
        super().__init__(detail)
        self.status_code = status_code
        self.detail = detail


def validate_and_decode_image(raw_bytes: bytes) -> ValidatedImage:
    if not raw_bytes:
        raise ImageValidationError(422, "Empty file uploaded.")
    if len(raw_bytes) > settings.VIGIL_MAX_UPLOAD_BYTES:
        raise ImageValidationError(
            413,
            f"File exceeds maximum allowed size of {settings.VIGIL_MAX_UPLOAD_BYTES // (1024 * 1024)} MB.",
        )

    image_hash = hashlib.sha256(raw_bytes).hexdigest()

    try:
        with Image.open(io.BytesIO(raw_bytes)) as img:
            fmt = (img.format or "").upper()
            if fmt not in ALLOWED_FORMATS:
                raise ImageValidationError(
                    415,
                    f"Unsupported image format '{fmt or 'unknown'}'. Only PNG and JPEG are accepted.",
                )
            img.load()
            width, height = img.size
            if width < settings.VIGIL_MIN_IMAGE_DIM or height < settings.VIGIL_MIN_IMAGE_DIM:
                raise ImageValidationError(
                    422,
                    f"Image dimensions ({width}x{height}) are below minimum {settings.VIGIL_MIN_IMAGE_DIM}x{settings.VIGIL_MIN_IMAGE_DIM} px.",
                )
            if width * height > settings.VIGIL_MAX_IMAGE_PIXELS:
                raise ImageValidationError(
                    422,
                    f"Image pixel count ({width * height}) exceeds maximum budget ({settings.VIGIL_MAX_IMAGE_PIXELS}).",
                )
            # Apply EXIF orientation if present, then convert to 8-bit grayscale
            oriented = ImageOps.exif_transpose(img).convert("L")
    except ImageValidationError:
        raise
    except (UnidentifiedImageError, OSError, ValueError) as exc:
        raise ImageValidationError(422, f"Corrupted or unreadable image file: {exc}") from exc

    arr = np.asarray(oriented, dtype=np.float32)
    contrast_std = float(np.std(arr))
    warnings: list[str] = []
    if contrast_std < 12.0:
        warnings.append(f"Extremely low contrast detected (std={contrast_std:.1f} < 12.0).")
    aspect = max(width, height) / max(1, min(width, height))
    if aspect > 2.5:
        warnings.append(f"Unusual aspect ratio ({width}x{height}); verify anatomical region and radiograph orientation.")

    return ValidatedImage(
        pil_image=oriented,
        image_format=fmt,
        width=width,
        height=height,
        image_hash=image_hash,
        contrast_std=round(contrast_std, 2),
        quality_warnings=warnings,
    )
