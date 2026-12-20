import io
import sys
from pathlib import Path
from PIL import Image
import pytest
from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.main import app


def _make_png_bytes(width: int = 256, height: int = 256, seed: int = 10) -> bytes:
    import numpy as np

    rng = np.random.default_rng(seed)
    arr = rng.integers(30, 220, size=(height, width), dtype=np.uint8)
    buf = io.BytesIO()
    Image.fromarray(arr, mode="L").save(buf, format="PNG")
    return buf.getvalue()


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        c.delete("/api/cases")
        yield c
        c.delete("/api/cases")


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
    first_id = q["entries"][0]["examination"]["id"]

    # Manual override on first case adds 0 bypasses to others and is duplicate-safe
    r_ov = client.post(f"/api/cases/{first_id}/override", json={"review_now": True, "reason": "Test override"})
    assert r_ov.status_code == 200
    assert r_ov.json()["reviewed"] is True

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
