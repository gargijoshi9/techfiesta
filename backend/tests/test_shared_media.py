"""Isolated storage tests using artificial PNG fixtures, not model outputs."""
import hashlib
import io
import sys
from pathlib import Path

import pytest
from PIL import Image
from sqlalchemy import select
from sqlalchemy.orm import sessionmaker

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.core.config import settings
from app.db import database
from app.models import Examination, StoredMedia, ModelPrediction
from app.utils import storage
from scripts.migrate_shared_media import migrate_case


def png(colour=100):
    b = io.BytesIO()
    Image.new("L", (64, 64), colour).save(b, "PNG")
    return b.getvalue()


@pytest.fixture
def isolated(tmp_path, monkeypatch):
    engine = database.create_app_engine(f"sqlite:///{(tmp_path / 'test.db').as_posix()}")
    database.Base.metadata.create_all(engine)
    monkeypatch.setattr(settings, "STORAGE_BACKEND", "database")
    monkeypatch.setattr(settings, "VIGIL_UPLOADS_DIR", tmp_path / "uploads")
    monkeypatch.setattr(settings, "VIGIL_HEATMAPS_DIR", tmp_path / "heatmaps")
    try:
        yield sessionmaker(bind=engine, autoflush=False)
    finally:
        engine.dispose()


def examination(db, raw, ref="pending"):
    ex = Examination(image_hash=hashlib.sha256(raw).hexdigest(), image_path=ref,
                     original_filename="test.png", image_format="PNG", width=64, height=64)
    db.add(ex)
    db.flush()
    return ex


def test_shared_roundtrip_across_sessions(isolated, monkeypatch, tmp_path):
    image, heatmap = png(), png(120)
    with isolated() as db:
        ex = examination(db, image)
        key = ex.id
        ex.image_path = storage.save_media(db, key, "image", image, expected_hash=ex.image_hash)
        hm = storage.save_media(db, key, "heatmap", heatmap)
        ref = ex.image_path
        db.commit()
    monkeypatch.setattr(settings, "VIGIL_UPLOADS_DIR", tmp_path / "different-laptop")
    monkeypatch.setattr(settings, "VIGIL_HEATMAPS_DIR", tmp_path / "different-heatmaps")
    with isolated() as db:
        assert storage.read_media(db, key, ref, "image") == (image, "image/png")
        assert storage.read_media(db, key, hm, "heatmap") == (heatmap, "image/png")
        with pytest.raises(storage.MediaMissing):
            storage.read_media(db, key + 1, ref, "image")
        with pytest.raises(storage.MediaMissing):
            storage.read_media(db, key, hm, "image")
        with pytest.raises(storage.MediaInvalid):
            storage.read_media(db, key, ref, "image", expected_hash="x")
        row = db.get(StoredMedia, ref.removeprefix("db://"))
        row.data = b"corrupt"
        db.commit()
        with pytest.raises(storage.MediaInvalid):
            storage.read_media(db, key, ref, "image")


def test_rollback_and_cascade(isolated):
    with isolated() as db:
        ex = examination(db, png())
        ex.image_path = storage.save_media(db, ex.id, "image", png())
        db.flush()
        db.rollback()
        assert db.scalars(select(StoredMedia)).all() == []
        assert db.scalars(select(Examination)).all() == []
        ex = examination(db, png())
        ex.image_path = storage.save_media(db, ex.id, "image", png())
        db.commit()
        db.delete(ex)
        db.commit()
        assert db.scalars(select(StoredMedia)).all() == []


def test_local_and_backfill(isolated, monkeypatch, tmp_path):
    monkeypatch.setattr(settings, "STORAGE_BACKEND", "local")
    raw = png()
    with isolated() as db:
        ex = examination(db, raw)
        ex.image_path = storage.save_media(db, ex.id, "image", raw)
        old = ex.image_path
        assert storage.read_media(db, ex.id, old, "image")[0] == raw
        heatmap_ref = storage.save_media(db, ex.id, "heatmap", png(130))
        ex.prediction = ModelPrediction(model_name="fixture", model_version="fixture", device="cpu",
                                        status="unavailable", heatmap_path=heatmap_ref, heatmap_status="available")
        db.commit()
        monkeypatch.setattr(settings, "STORAGE_BACKEND", "database")
        with pytest.raises(storage.MediaMissing):
            storage.read_media(db, ex.id, old, "image")
        assert migrate_case(db, ex) == {"image": "ready", "heatmap": "ready"}
        assert ex.image_path == old
        assert not db.scalars(select(StoredMedia)).all()
        assert migrate_case(db, ex, apply=True) == {"image": "copied", "heatmap": "copied"}
        db.commit()
        assert storage.read_media(db, ex.id, ex.image_path, "image")[0] == raw
        assert storage.read_local_media(old, "image") == raw
        assert migrate_case(db, ex, apply=True) == {"image": "shared", "heatmap": "shared"}


def test_no_guessed_or_traversal_paths(isolated):
    with pytest.raises(storage.StorageError):
        storage.read_local_media("local://../secret.png", "image")
    with pytest.raises(storage.StorageError):
        storage.read_local_media("https://example.com/test.png", "image")
    with pytest.raises(storage.StorageError):
        storage.read_local_media("/outside/laptop/photo.png", "image")
    with pytest.raises(storage.MediaInvalid):
        storage.validate_media(b"not a png", "image")


def test_corrupt_legacy_not_migrated(isolated, monkeypatch):
    monkeypatch.setattr(settings, "STORAGE_BACKEND", "local")
    with isolated() as db:
        ex = examination(db, png())
        ex.image_path = storage.save_media(db, ex.id, "image", png(88))
        db.commit()
        old = ex.image_path
        monkeypatch.setattr(settings, "STORAGE_BACKEND", "database")
        assert migrate_case(db, ex, apply=True)["image"] == "missing_or_invalid"
        assert ex.image_path == old
        assert not db.scalars(select(StoredMedia)).all()


def test_storage_mode(monkeypatch):
    monkeypatch.setattr(settings, "STORAGE_BACKEND", "auto")
    assert storage.storage_mode("sqlite") == "local"
    assert storage.storage_mode("postgresql") == "database"
    monkeypatch.setattr(settings, "STORAGE_BACKEND", "s3")
    with pytest.raises(storage.StorageError):
        storage.storage_mode("postgresql")


def test_failed_reference_migration_is_non_destructive(isolated, monkeypatch):
    # Simulate an old SQLite schema, then run the actual startup helper twice.
    from sqlalchemy import text, inspect
    with isolated() as db:
        engine = db.get_bind()
        ex = examination(db, png())
        ex.prediction = ModelPrediction(model_name="fixture", model_version="fixture",
                                        device="cpu", status="unavailable")
        db.commit()
        key = ex.id
    with engine.begin() as conn:
        conn.execute(text("ALTER TABLE model_predictions DROP COLUMN reference_version"))
    monkeypatch.setattr(database, "engine", engine)
    database.ensure_model_evidence_column()
    database.ensure_model_evidence_column()
    assert "reference_version" in {c["name"] for c in inspect(engine).get_columns("model_predictions")}
    with isolated() as db:
        ex = db.get(Examination, key)
        assert ex.prediction.reference_version is None
        assert ex.needs_manual_review
