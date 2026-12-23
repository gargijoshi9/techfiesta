"""Bounded, path-safe media validation independent of SQLAlchemy."""
import hashlib
import io
import re
from pathlib import Path
from PIL import Image
from ..core.config import REPO_ROOT, settings

DB_PREFIX = "db://"
LOCAL_PREFIX = "local://"
KEY_PATTERN = re.compile(r"[0-9a-f]{32}")
FILE_PATTERN = re.compile(r"[0-9a-f]{32}\.(png|jpg)")


class StorageError(Exception):
    """Storage unavailable or invalid, with non-sensitive messages."""


class MediaMissing(StorageError):
    pass


class MediaInvalid(StorageError):
    pass


def storage_mode(dialect: str) -> str:
    mode = settings.STORAGE_BACKEND.strip().lower()
    if mode == "auto":
        return "database" if dialect == "postgresql" else "local"
    if mode not in ("database", "local"):
        raise StorageError("Unsupported storage mode. Use auto, database or local.")
    return mode


def _root(kind: str) -> Path:
    if kind == "image":
        return settings.VIGIL_UPLOADS_DIR.resolve()
    if kind == "heatmap":
        return settings.VIGIL_HEATMAPS_DIR.resolve()
    raise MediaInvalid("Invalid media kind.")


def _limit(kind: str) -> int:
    _root(kind)
    return settings.VIGIL_MAX_UPLOAD_BYTES if kind == "image" else settings.VIGIL_MAX_HEATMAP_BYTES


def _digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def validate_media(data: bytes, kind: str, expected_hash: str | None = None,
                   expected_format: str | None = None) -> str:
    if not data or len(data) > _limit(kind):
        raise MediaInvalid("Stored media is empty or exceeds the size limit.")
    if expected_hash and _digest(data) != expected_hash:
        raise MediaInvalid("Stored radiograph hash mismatch.")
    try:
        with Image.open(io.BytesIO(data)) as image:
            fmt = image.format
            if fmt not in ({"PNG"} if kind == "heatmap" else {"PNG", "JPEG"}):
                raise MediaInvalid("Stored media has an unsupported format.")
            if expected_format and fmt != expected_format.upper():
                raise MediaInvalid("Stored media format mismatch.")
            if image.width * image.height > settings.VIGIL_MAX_IMAGE_PIXELS:
                raise MediaInvalid("Stored media exceeds the pixel limit.")
            image.verify()
    except (OSError, ValueError, SyntaxError, Image.DecompressionBombError) as exc:
        raise MediaInvalid("Stored media is unreadable.") from exc
    return "image/png" if fmt == "PNG" else "image/jpeg"


def _local_path(ref: str, kind: str) -> Path:
    root = _root(kind)
    if ref.startswith(LOCAL_PREFIX):
        name = ref[len(LOCAL_PREFIX):]
        if not FILE_PATTERN.fullmatch(name):
            raise MediaInvalid("Invalid local media reference.")
        candidate = root / name
    else:
        # Legacy paths are allowed only inside the configured media directory.
        # Never fetch remote URLs or guess a foreign laptop's basename.
        if "://" in ref:
            raise MediaInvalid("Unsupported media reference.")
        candidate = Path(ref)
        if not candidate.is_absolute():
            candidate = REPO_ROOT / candidate
    candidate = candidate.resolve()
    if not candidate.is_relative_to(root) or candidate == root:
        raise MediaMissing("Media is not available in this laptop's configured storage.")
    return candidate


def read_local_media(ref: str, kind: str) -> bytes:
    path = _local_path(ref, kind)
    try:
        with path.open("rb") as file:
            data = file.read(_limit(kind) + 1)
    except FileNotFoundError as exc:
        raise MediaMissing("Stored media is missing.") from exc
    except OSError as exc:
        raise StorageError("Unable to read stored media.") from exc
    if len(data) > _limit(kind):
        raise MediaInvalid("Stored media exceeds the size limit.")
    return data


