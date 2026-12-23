import io
import sys
from pathlib import Path
from PIL import Image
import pytest
from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app import main as main_module
from app.main import app
from app.db import database as db_module
from app.core.config import settings
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from datetime import datetime, timedelta, timezone
from app.models import ModelPrediction
from app.models import Examination


def _make_png_bytes(width: int = 256, height: int = 256, seed: int = 10) -> bytes:
    import numpy as np

    rng = np.random.default_rng(seed)
    arr = rng.integers(30, 220, size=(height, width), dtype=np.uint8)
    buf = io.BytesIO()
    Image.fromarray(arr, mode="L").save(buf, format="PNG")
    return buf.getvalue()


@pytest.fixture
def client(tmp_path, monkeypatch):
    """Never clear the user's database or use their runtime image directories."""
    engine = create_engine(f"sqlite:///{(tmp_path / 'test.db').as_posix()}",
                           connect_args={"check_same_thread": False})
    factory = sessionmaker(bind=engine, autoflush=False)
    monkeypatch.setattr(db_module, "engine", engine)
    monkeypatch.setattr(db_module, "SessionLocal", factory)
    monkeypatch.setattr(main_module, "engine", engine)
    monkeypatch.setattr(main_module, "SessionLocal", factory)
    monkeypatch.setattr(settings, "VIGIL_DATA_DIR", tmp_path)
    monkeypatch.setattr(settings, "VIGIL_WEIGHTS_DIR", tmp_path / "weights")
    monkeypatch.setattr(settings, "VIGIL_UPLOADS_DIR", tmp_path / "uploads")
    monkeypatch.setattr(settings, "VIGIL_HEATMAPS_DIR", tmp_path / "heatmaps")
    monkeypatch.setattr(settings, "STORAGE_BACKEND", "local")
    monkeypatch.setattr(settings, "VIGIL_BYPASS_CAP", 2)
    monkeypatch.setattr(settings, "VIGIL_WAIT_PROTECTION_SECONDS", 600)
    monkeypatch.setattr(settings, "VIGIL_FLAG_THRESHOLD", .5)
    # API behavior test, not an inference benchmark; explicitly unavailable ML.
    monkeypatch.setattr(main_module.model_service, "load", lambda: None)
    monkeypatch.setattr(main_module.model_service, "ensure_loaded", lambda: False)
    monkeypatch.setattr(main_module.model_service, "loaded", False)
    try:
        with TestClient(app) as c:
            yield c
    finally:
        engine.dispose()


def test_health_and_model_status(client: TestClient):
    r = client.get("/api/health")
    assert r.status_code == 200
    data = r.json()
    assert data["database"] == "ok"

    m = client.get("/api/model/status")
    assert m.status_code == 200
    ms = m.json()
    assert ms["model_name"] == "densenet121-res224-chex"
    assert ms["bypass_cap"] == 2


def test_invalid_file_rejection(client: TestClient):
    r_bad = client.post("/api/cases/upload", files={"file": ("bad.txt", b"not an image", "text/plain")})
    assert r_bad.status_code in (415, 422)

    r_empty = client.post("/api/cases/upload", files={"file": ("empty.png", b"", "image/png")})
    assert r_empty.status_code == 422


def test_upload_batch_queue_and_bypass_cap(client: TestClient):
    # Upload 4 distinct images
    files = [
        ("files", (f"cxr_{i}.png", _make_png_bytes(256, 256, seed=100 + i), "image/png"))
        for i in range(4)
    ]
    r_batch = client.post("/api/cases/upload-batch", files=files)
    assert r_batch.status_code == 200
    assert r_batch.json()["uploaded"] == 4

    q = client.get("/api/queue").json()
    assert q["total_pending"] == 4
    assert q["entries"][0]["is_next_suggested"] is True
    assert q["entries"][0]["examination"]["id"] == q["next_suggested"]["examination"]["id"]
    first_id = q["entries"][0]["examination"]["id"]

    # A case requiring human attention is counted while pending and removed
    # from that count once a clinician reviews it manually.
    with db_module.SessionLocal() as db:
        exam = db.query(Examination).filter(Examination.id == first_id).one()
        exam.needs_manual_review = True
        db.commit()
    manual_before = client.get("/api/dashboard/stats").json()["manual_review_pending"]

    # Manual override on first case adds 0 bypasses to others and is duplicate-safe
    r_ov = client.post(f"/api/cases/{first_id}/override", json={"review_now": True, "reason": "Test override"})
    assert r_ov.status_code == 200
    assert r_ov.json()["reviewed"] is True
    manual_after = client.get("/api/dashboard/stats").json()["manual_review_pending"]
    assert manual_after == manual_before - 1

    # Duplicate review must be rejected with 409
    r_dup = client.post(f"/api/cases/{first_id}/review", json={"action_type": "suggested_review"})
    assert r_dup.status_code == 409

    # Policy comparison works on recorded cases
    cmp_res = client.get("/api/queue/compare?cap=2")
    assert cmp_res.status_code == 200
    assert cmp_res.json()["total_cases"] == 4
    assert len(cmp_res.json()["policies"]) == 3

    # Stats & audit endpoints work
    st = client.get("/api/dashboard/stats").json()
    assert st["total_examinations"] == 4
    assert st["total_reviewed"] == 1
    assert st["total_pending"] == 3

    aud = client.get("/api/audit").json()
    assert len(aud) >= 4

def seed_queue(wait=1):
    """Synthetic test records only; not predictions from medical images."""
    with db_module.SessionLocal() as db:
        now = datetime.now(timezone.utc)
        for i, score in enumerate([.1, .9, .9, .9]):
            ex = Examination(case_code=f"TEST-{i}", image_hash=f"test-{i}",
                             image_path="unused", original_filename="fixture.png",
                             image_format="PNG", width=256, height=256,
                             upload_timestamp=now-timedelta(seconds=wait-i*.01),
                             needs_manual_review=False, body_part="chest", region_source="operator")
            db.add(ex)
            db.flush()
            db.add(ModelPrediction(examination_id=ex.id, model_name="fixture",
                                   model_version="test", device="cpu", status="available",
                                   pneumothorax_score=score, model_evidence={"test_fixture": True}))
        db.commit()


def test_live_cap_and_stale_request(client):
    seed_queue()
    snapshot = client.get("/api/queue").json()
    assert [x["examination"]["case_code"] for x in snapshot["entries"]] == ["TEST-1","TEST-2","TEST-0","TEST-3"]
    old = next(x["examination"] for x in snapshot["entries"] if x["examination"]["case_code"] == "TEST-0")
    assert old["bypass_count"] == 0  # preview did not mutate counts
    assert client.post(f"/api/cases/{old['id']}/review", json={"action_type":"suggested_review"}).status_code == 409
    for code in ("TEST-1", "TEST-2"):
        next_case = client.get("/api/queue").json()["next_suggested"]["examination"]
        assert next_case["case_code"] == code
        result = client.post(f"/api/cases/{next_case['id']}/review", json={"action_type":"suggested_review"})
        assert result.status_code == 200
        assert "TEST-0" in result.json()["displaced_case_codes"]
    next_case = client.get("/api/queue").json()["next_suggested"]["examination"]
    assert next_case["case_code"] == "TEST-0"
    assert next_case["bypass_count"] == 2
    assert next_case["protection_reason"] == "bypass"


def test_live_age_and_emergency(client):
    seed_queue(wait=601)
    q = client.get("/api/queue").json()
    assert q["next_suggested"]["examination"]["case_code"] == "TEST-0"
    assert q["next_suggested"]["examination"]["protection_reason"] == "waiting_time"
    last = q["entries"][-1]["examination"]
    assert client.post(f"/api/cases/{last['id']}/override", json={"manual_priority":True}).status_code == 200
    assert client.get("/api/queue").json()["next_suggested"]["examination"]["id"] == last["id"]
    result = client.post(f"/api/cases/{last['id']}/review", json={"action_type":"suggested_review"})
    assert result.status_code == 200
    assert result.json()["displaced_case_codes"] == []


def test_simulation_endpoint(client):
    res = client.get("/api/queue/simulate?count=12&repeats=2&seed=4")
    assert res.status_code == 200
    result = res.json()
    assert result["source"] == "synthetic"
    assert all(p["completed"] == 24 for p in result["policies"])
    assert result["policies"][2]["protection_violations"] == 0
    assert client.get("/api/queue/simulate?count=0").status_code == 422


def test_clinician_priority_workflow(client):
    seed_queue(wait=601)
    q = client.get("/api/queue").json()
    cases = {x["examination"]["case_code"]: x["examination"] for x in q["entries"]}
    urgent = cases["TEST-1"]
    emergency = cases["TEST-3"]
    for ex, level in ((urgent, "urgent"), (emergency, "emergency")):
        res = client.post(f"/api/cases/{ex['id']}/priority",
                          json={"level": level, "reason": "Research fixture operator decision",
                                "expected_version": ex["priority_version"]})
        assert res.status_code == 200, res.text
        assert res.json()["priority_level"] == level
        assert res.json()["priority_version"] == 1
    q = client.get("/api/queue").json()
    assert q["next_suggested"]["examination"]["id"] == emergency["id"]
    stats = client.get("/api/dashboard/stats").json()
    assert stats["emergency_pending"] == 1
    assert stats["emergency_unacknowledged"] == 1
    assert stats["urgent_pending"] == 1
    ack = client.post(f"/api/cases/{emergency['id']}/priority/acknowledge", json={"expected_version": 1})
    assert ack.status_code == 200, ack.text
    assert ack.json()["priority_level"] == "emergency"
    assert ack.json()["emergency_acknowledged_at"] is not None
    assert client.get("/api/dashboard/stats").json()["emergency_unacknowledged"] == 0
    assert client.get("/api/queue").json()["next_suggested"]["examination"]["id"] == emergency["id"]
    stale = client.post(f"/api/cases/{emergency['id']}/priority",
                        json={"level":"routine","reason":"stale","expected_version":1})
    assert stale.status_code == 409
    hist = client.get(f"/api/cases/{emergency['id']}/priority/history").json()
    assert {e["event_type"] for e in hist} == {"clinical_priority_changed","emergency_acknowledged"}
    rev = client.post(f"/api/cases/{emergency['id']}/review", json={"action_type":"suggested_review"})
    assert rev.status_code == 200, rev.text
    assert rev.json()["displaced_case_codes"] == []
    q = client.get("/api/queue").json()
    assert q["next_suggested"]["examination"]["id"] == urgent["id"]
    assert all(e["examination"]["bypass_count"] == 0 for e in q["entries"])
    assert client.post(f"/api/cases/{emergency['id']}/priority",
                       json={"level":"routine","reason":"after review","expected_version":2}).status_code == 409


def test_priority_validation_and_deescalation(client):
    seed_queue()
    case = client.get("/api/queue").json()["next_suggested"]["examination"]
    base = f"/api/cases/{case['id']}/priority"
    assert client.post(base,json={"level":"critical","reason":"demo","expected_version":0}).status_code == 422
    assert client.post(base,json={"level":"emergency","reason":" ","expected_version":0}).status_code == 422
    assert client.post(base+"/acknowledge",json={"expected_version":0}).status_code == 409
    e = client.post(base,json={"level":"emergency","reason":"demo","expected_version":0})
    assert e.status_code == 200
    assert client.post(base+"/acknowledge",json={"expected_version":1}).status_code == 200
    down=client.post(base,json={"level":"routine","reason":"operator reassessed","expected_version":2})
    assert down.status_code == 200
    assert down.json()["manual_priority"] is False
    assert down.json()["emergency_acknowledged_at"] is None
    assert client.get("/api/dashboard/stats").json()["emergency_pending"] == 0
    assert client.post(base,json={"level":"emergency","reason":"new decision","expected_version":3}).json()["emergency_acknowledged_at"] is None


def test_clinical_priority_migration_preserves_legacy(tmp_path, monkeypatch):
    from sqlalchemy import text, inspect
    engine=create_engine(f"sqlite:///{(tmp_path/'legacy.db').as_posix()}")
    monkeypatch.setattr(db_module,"engine",engine)
    try:
        with engine.begin() as conn:
            conn.execute(text("CREATE TABLE examinations (id INTEGER PRIMARY KEY, manual_priority BOOLEAN, review_status TEXT)"))
            conn.execute(text("INSERT INTO examinations VALUES (1, TRUE, 'pending'), (2, FALSE, 'reviewed')"))
        db_module.ensure_clinical_priority_columns()
        db_module.ensure_clinical_priority_columns()
        with engine.connect() as conn:
            rows=conn.execute(text("SELECT id, priority_level, priority_reason, priority_version, emergency_acknowledged_at FROM examinations ORDER BY id")).all()
        assert rows[0][1] == "emergency" and rows[0][3] == 0 and rows[0][4] is None
        assert rows[1][1] == "unassigned" and rows[1][2] is None
    finally:
        engine.dispose()

def test_region_routing_and_correction(client, monkeypatch):
    from app.services import ingestion
    def reject_chest(*args, **kwargs):
        raise AssertionError("Non-chest images must never enter chest inference")
    monkeypatch.setattr(ingestion.model_service, "predict", reject_chest)
    image = _make_png_bytes(seed=812)
    def upload(part=None):
        return client.post("/api/cases/upload", files={"file": ("x.png", image, "image/png")},
                           data={"body_part": part} if part else {})
    initial = upload().json()
    assert initial["body_part"] == "unknown"
    assert initial["prediction"]["pneumothorax_score"] is None
    assert initial["needs_manual_review"]
    assert upload("wrist").json()["body_part"] == "unknown"  # duplicate doesn't reroute
    case_id = initial["id"]
    url = f"/api/cases/{case_id}/region"
    payload = {"body_part": "wrist", "expected_version": 0, "reason": "Confirmed wrist"}
    response = client.post(url, json=payload)
    assert response.status_code == 200, response.text
    wrist = response.json()
    assert wrist["body_part"] == "wrist" and wrist["region_version"] == 1
    assert wrist["prediction"]["status"] == "unavailable" and wrist["prediction"]["pathology_scores"] == {}
    assert wrist["prediction"]["pneumothorax_score"] is None and not wrist["is_flagged"]
    assert wrist["upload_timestamp"] == initial["upload_timestamp"]
    assert wrist["priority_version"] == initial["priority_version"]
    assert client.post(url, json=payload).status_code == 409
    assert client.get(f"/api/cases/{case_id}/anatomy-suggestion").json()["status"] == "unavailable"
    assert client.get(f"/api/cases/{case_id}/heatmap").status_code == 404
    assert client.get("/api/model/metrics").json()["processed_count"] == 0
    assert client.post(f"/api/cases/{case_id}/review", json={"action_type":"manual_override"}).status_code == 200
    assert client.post(url, json={**payload, "expected_version":1}).status_code == 409


def test_valid_regional_score_does_not_promote_queue(client, monkeypatch):
    from app.ml import regional_models
    monkeypatch.setattr(regional_models, "predict", lambda *_: {
        "status":"available", "scores":{"normal":.01,"abnormal":.99}, "version":"test"})
    response = client.post("/api/cases/upload", files={"file": ("knee.png", _make_png_bytes(seed=813), "image/png")},
                           data={"body_part":"knee"})
    assert response.status_code == 200, response.text
    ex = response.json()
    assert ex["prediction"]["pathology_scores"]["Abnormality"] == .99
    assert ex["prediction"]["pneumothorax_score"] is None
    assert ex["needs_manual_review"] and not ex["is_flagged"]
    assert ex["priority_level"] == "unassigned"


def test_invalid_region(client):
    assert client.post("/api/cases/upload", files={"file":("x.png", _make_png_bytes(), "image/png")},
                       data={"body_part":"invalid"}).status_code == 422

def test_region_migration_preserves_legacy(tmp_path, monkeypatch):
    from sqlalchemy import text
    engine = create_engine(f"sqlite:///{(tmp_path/'legacy-region.db').as_posix()}")
    monkeypatch.setattr(db_module, "engine", engine)
    with engine.begin() as conn:
        conn.execute(text("CREATE TABLE examinations (id INTEGER PRIMARY KEY, review_status TEXT, needs_manual_review BOOLEAN)"))
        conn.execute(text("INSERT INTO examinations VALUES (1, 'pending', 0), (2, 'reviewed', 0)"))
    db_module.ensure_region_columns()
    db_module.ensure_region_columns()
    with engine.connect() as conn:
        rows = conn.execute(text("SELECT body_part, region_source, region_version, needs_manual_review FROM examinations ORDER BY id")).all()
        assert rows == [("chest", "legacy_unconfirmed", 0, 1), ("chest", "legacy_unconfirmed", 0, 0)]
    engine.dispose()


def test_confirmed_chest_uses_existing_pipeline(client, monkeypatch):
    from app.ml import regional_models
    from app.services import ingestion
    original = ingestion.model_service.predict
    calls = []
    def predict(prep):
        calls.append(True)
        return original(prep)
    monkeypatch.setattr(ingestion.model_service, "predict", predict)
    monkeypatch.setattr(ingestion.model_service, "secondary_models", [])
    def no_regional(*args):
        raise AssertionError("Chest must use original model pipeline")
    monkeypatch.setattr(regional_models, "predict", no_regional)
    response = client.post("/api/cases/upload",
                           files={"file":("chest.png", _make_png_bytes(seed=814), "image/png")},
                           data={"body_part":"chest"})
    assert response.status_code == 200, response.text
    ex = response.json()
    assert ex["body_part"] == "chest" and ex["region_source"] == "operator"
    assert ex["prediction"]["model_name"] == "densenet121-res224-chex"
    assert ex["prediction"]["target_finding"] == "Pneumothorax"
    assert len(calls) == 1
    assert client.get("/api/model/metrics").json()["processed_count"] == 1


def test_database_media_api(client, monkeypatch, tmp_path):
    from app.models import StoredMedia
    from app.utils.storage import save_media
    from sqlalchemy import select

    monkeypatch.setattr(settings, "STORAGE_BACKEND", "database")
    raw = _make_png_bytes(seed=456)
    result = client.post("/api/cases/upload", files={"file": ("fixture.png", raw, "image/png")})
    assert result.status_code == 200, result.text
    case_id = result.json()["id"]
    overlay_fixture = _make_png_bytes(seed=789)
    with db_module.SessionLocal() as db:
        ex = db.get(Examination, case_id)
        assert ex.image_path.startswith("db://")
        ex.prediction.heatmap_path = save_media(db, case_id, "heatmap", overlay_fixture)
        ex.prediction.heatmap_status = "available"
        db.commit()
    monkeypatch.setattr(settings, "VIGIL_UPLOADS_DIR", tmp_path / "other_laptop_uploads")
    monkeypatch.setattr(settings, "VIGIL_HEATMAPS_DIR", tmp_path / "other_laptop_heatmaps")
    image = client.get(f"/api/cases/{case_id}/image")
    assert image.content == raw and image.status_code == 200
    assert "no-store" in image.headers["cache-control"]
    overlay = client.get(f"/api/cases/{case_id}/heatmap")
    assert overlay.status_code == 200 and overlay.content == overlay_fixture
    assert client.get("/api/health").json()["storage_backend"] == "database"
    assert client.delete(f"/api/cases/{case_id}").status_code == 200
    assert client.get(f"/api/cases/{case_id}/image").status_code == 404
    with db_module.SessionLocal() as db:
        assert db.scalars(select(StoredMedia)).all() == []
