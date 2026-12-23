"""
Storage abstraction supporting local filesystem storage (active) and
future AWS S3 object storage (STORAGE_BACKEND=s3) without storing
temporary signed URLs in PostgreSQL.
"""
import re
from pathlib import Path
from PIL import Image

from ..core.config import settings


def sanitize_stem(name: str) -> str:
    stem = Path(name).stem
    cleaned = re.sub(r"[^A-Za-z0-9_-]+", "_", stem).strip("_")
    return cleaned[:48] or "radiograph"


def ensure_local_storage_backend() -> None:
    if settings.STORAGE_BACKEND.lower() == "s3":
        raise NotImplementedError(
            "STORAGE_BACKEND=s3 is prepared for future AWS S3 integration; "
            "currently only STORAGE_BACKEND=local is active."
        )


def is_local_storage_path(path_str: str | None) -> bool:
    if not path_str:
        return False
    return not path_str.startswith(("s3://", "https://", "http://"))


def save_upload_image(image_hash: str, image_format: str, raw_bytes: bytes) -> Path:
    ensure_local_storage_backend()
    settings.VIGIL_UPLOADS_DIR.mkdir(parents=True, exist_ok=True)
    ext = "png" if image_format.upper() == "PNG" else "jpg"
    target = settings.VIGIL_UPLOADS_DIR / f"{image_hash[:24]}.{ext}"
    target.write_bytes(raw_bytes)
    return target


def save_heatmap_image(case_code: str, image_hash: str, overlay: Image.Image) -> Path:
    ensure_local_storage_backend()
    settings.VIGIL_HEATMAPS_DIR.mkdir(parents=True, exist_ok=True)
    target = settings.VIGIL_HEATMAPS_DIR / f"{case_code}_{image_hash[:12]}_gradcam.png"
    overlay.save(target, format="PNG")
    return target


def remove_file_if_exists(path_str: str | None) -> None:
    if not path_str or not is_local_storage_path(path_str):
        return
    p = Path(path_str)
    if p.exists() and p.is_file():
        p.unlink()
