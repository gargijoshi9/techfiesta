"""Private media storage. Database writes share the caller's transaction."""
import io
import os
import tempfile
from pathlib import Path
from uuid import uuid4

from PIL import Image
from sqlalchemy import inspect, select
from sqlalchemy.orm import Session

from ..models import StoredMedia
from .media_validation import (
    DB_PREFIX, LOCAL_PREFIX, KEY_PATTERN, StorageError, MediaMissing, MediaInvalid,
    storage_mode, validate_media, read_local_media, _root, _digest, _local_path,
)

def validate_storage(engine) -> None:
    storage_mode(engine.dialect.name)
    if not inspect(engine).has_table("stored_media"):
        raise StorageError("Shared media table missing. Apply Alembic migrations before startup.")


def save_media(db: Session, examination_id: int, kind: str, data: bytes,
               *, expected_hash: str | None = None, expected_format: str | None = None,
               force_database: bool = False) -> str:
    content_type = validate_media(data, kind, expected_hash, expected_format)
    key = uuid4().hex
    if force_database or storage_mode(db.get_bind().dialect.name) == "database":
        db.add(StoredMedia(id=key, examination_id=examination_id, kind=kind,
                           content_type=content_type, sha256=_digest(data),
                           byte_count=len(data), data=data))
        return DB_PREFIX + key
    root = _root(kind)
    suffix = ".png" if content_type == "image/png" else ".jpg"
    target = root / (key + suffix)
    tmp = None
    try:
        root.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(dir=root, delete=False) as f:
            tmp = Path(f.name)
            f.write(data)
        os.replace(tmp, target)
    except OSError as exc:
        raise StorageError("Unable to save media to local storage.") from exc
    finally:
        if tmp is not None:
            try:
                tmp.unlink(missing_ok=True)
            except OSError:
                pass
    return LOCAL_PREFIX + target.name


def read_media(db: Session, examination_id: int, ref: str | None, kind: str,
               *, expected_hash: str | None = None, expected_format: str | None = None) -> tuple[bytes, str]:
    if not ref:
        raise MediaMissing("Stored media is unavailable.")
    if ref.startswith(DB_PREFIX):
        key = ref[len(DB_PREFIX):]
        if not KEY_PATTERN.fullmatch(key):
            raise MediaInvalid("Invalid database media reference.")
        row = db.scalar(select(StoredMedia).where(StoredMedia.id == key,
                          StoredMedia.examination_id == examination_id, StoredMedia.kind == kind))
        if row is None:
            raise MediaMissing("Stored media is missing from the database.")
        data = bytes(row.data)
        if len(data) != row.byte_count or _digest(data) != row.sha256:
            raise MediaInvalid("Stored media failed its integrity check.")
        content_type = validate_media(data, kind, expected_hash, expected_format)
        if content_type != row.content_type:
            raise MediaInvalid("Stored media type mismatch.")
    else:
        # Shared mode never silently serves potentially unrelated laptop files.
        if storage_mode(db.get_bind().dialect.name) == "database":
            raise MediaMissing("Legacy media has not been migrated to shared storage.")
        data = read_local_media(ref, kind)
        content_type = validate_media(data, kind, expected_hash, expected_format)
    return data, content_type


def save_heatmap_image(db: Session, examination_id: int, overlay: Image.Image) -> str:
    buffer = io.BytesIO()
    try:
        overlay.save(buffer, format="PNG")
    except (OSError, ValueError) as exc:
        raise StorageError("Unable to encode heatmap.") from exc
    return save_media(db, examination_id, "heatmap", buffer.getvalue())


def delete_database_media(db: Session, examination_id: int, ref: str | None, kind: str) -> None:
    if ref and ref.startswith(DB_PREFIX):
        key = ref[len(DB_PREFIX):]
        row = db.scalar(select(StoredMedia).where(StoredMedia.id == key,
                        StoredMedia.examination_id == examination_id, StoredMedia.kind == kind))
        if row is not None:
            db.delete(row)


def cleanup_local_media(ref: str | None, kind: str, dialect: str) -> None:
    # Only delete newly managed unique local files, never legacy paths (which
    # may be shared or owned by another laptop). Cleanup follows DB commit.
    if ref and ref.startswith(LOCAL_PREFIX) and storage_mode(dialect) == "local":
        try:
            _local_path(ref, kind).unlink(missing_ok=True)
        except (OSError, StorageError):
            pass
