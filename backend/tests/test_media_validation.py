"""Storage validation tests runnable without SQLAlchemy, Torch or pytest."""
import hashlib
import io
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from PIL import Image
from app.core.config import settings
from app.utils.media_validation import (
    MediaInvalid, MediaMissing, StorageError, read_local_media, validate_media, storage_mode,
)


def picture(fmt="PNG"):
    buffer = io.BytesIO()
    Image.new("L", (64, 64), 120).save(buffer, fmt)
    return buffer.getvalue()


class TestValidation(unittest.TestCase):
    def test_hash_and_media_type(self):
        data = picture()
        self.assertEqual(validate_media(data, "image", hashlib.sha256(data).hexdigest(), "PNG"), "image/png")
        self.assertEqual(validate_media(picture("JPEG"), "image"), "image/jpeg")
        with self.assertRaises(MediaInvalid):
            validate_media(data, "image", "incorrect")
        with self.assertRaises(MediaInvalid):
            validate_media(data, "image", expected_format="JPEG")

    def test_overlay_must_be_png(self):
        with self.assertRaises(MediaInvalid):
            validate_media(picture("JPEG"), "heatmap")

    def test_reject_invalid_bytes_and_limits(self):
        for data in (b"", b"not an image"):
            with self.assertRaises(MediaInvalid):
                validate_media(data, "image")
        with patch.object(settings, "VIGIL_MAX_UPLOAD_BYTES", 10):
            with self.assertRaises(MediaInvalid):
                validate_media(picture(), "image")
        with patch.object(settings, "VIGIL_MAX_IMAGE_PIXELS", 10):
            with self.assertRaises(MediaInvalid):
                validate_media(picture(), "image")

    def test_local_path_scope(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            uploads = root / "uploads"
            uploads.mkdir()
            name = "a" * 32 + ".png"
            (uploads / name).write_bytes(picture())
            outside = root / "secret.png"
            outside.write_bytes(picture())
            with patch.object(settings, "VIGIL_UPLOADS_DIR", uploads):
                self.assertEqual(read_local_media("local://" + name, "image"), picture())
                self.assertEqual(read_local_media(str(uploads / name), "image"), picture())
                for ref in ("local://../secret.png", "https://example.com/image", str(outside)):
                    with self.assertRaises(StorageError):
                        read_local_media(ref, "image")
                with self.assertRaises(MediaMissing):
                    read_local_media("local://" + "b" * 32 + ".png", "image")

    def test_symlink_escape(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            uploads = root / "uploads"
            uploads.mkdir()
            outside = root / "secret.png"
            outside.write_bytes(picture())
            name = "c" * 32 + ".png"
            try:
                (uploads / name).symlink_to(outside)
            except OSError:
                self.skipTest("Symlinks unavailable")
            with patch.object(settings, "VIGIL_UPLOADS_DIR", uploads):
                with self.assertRaises(MediaMissing):
                    read_local_media("local://" + name, "image")

    def test_auto_no_silent_fallback(self):
        with patch.object(settings, "STORAGE_BACKEND", "auto"):
            self.assertEqual(storage_mode("sqlite"), "local")
            self.assertEqual(storage_mode("postgresql"), "database")
        with patch.object(settings, "STORAGE_BACKEND", "unsupported"):
            with self.assertRaises(StorageError):
                storage_mode("postgresql")


if __name__ == "__main__":
    unittest.main()
