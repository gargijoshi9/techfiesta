from pathlib import Path

import numpy as np
import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.ml.calibration import (
    apply_calibration,
    compute_classification_metrics,
    expected_calibration_error,
    fit_platt_scaling,
    fit_temperature_scaling,
    load_calibration_artifact,
    stable_sigmoid,
)


def test_stable_sigmoid_handles_extreme_logits():
    logits = np.array([-1000.0, -50.0, 0.0, 50.0, 1000.0])
    probs = stable_sigmoid(logits)
    assert np.all(np.isfinite(probs))
    assert probs[0] < 1e-12
    assert pytest.approx(probs[2], abs=1e-6) == 0.5
    assert probs[4] > 1.0 - 1e-12


def test_platt_and_temperature_scaling_improve_or_fit_cleanly():
    rng = np.random.default_rng(42)
    y = np.array([0] * 80 + [1] * 20, dtype=int)
    logits = np.where(y == 1, rng.normal(1.2, 0.6, size=100), rng.normal(-1.5, 0.6, size=100))

    platt = fit_platt_scaling(logits, y)
    assert platt["method"] == "platt_scaling"
    p_platt = apply_calibration(logits, platt)
    assert p_platt.shape == logits.shape
    assert np.all((p_platt >= 0.0) & (p_platt <= 1.0))

    temp = fit_temperature_scaling(logits, y)
    assert temp["method"] == "temperature_scaling"
    assert temp["temperature"] > 0
    p_temp = apply_calibration(logits, temp)
    assert np.all((p_temp >= 0.0) & (p_temp <= 1.0))


def test_classification_metrics_and_ece():
    y = np.array([0, 0, 0, 1, 1, 1])
    scores = np.array([0.1, 0.2, 0.6, 0.4, 0.8, 0.9])
    metrics = compute_classification_metrics(y, scores, threshold=0.5, bootstrap_n=20)
    assert metrics["tp"] == 2
    assert metrics["fp"] == 1
    assert metrics["tn"] == 2
    assert metrics["fn"] == 1
    assert pytest.approx(metrics["sensitivity"], abs=1e-4) == 2 / 3
    assert pytest.approx(metrics["specificity"], abs=1e-4) == 2 / 3
    assert 0.0 <= metrics["auroc"] <= 1.0
    assert 0.0 <= expected_calibration_error(y, scores, n_bins=5) <= 1.0


def test_missing_calibration_artifact_returns_none(tmp_path: Path):
    assert load_calibration_artifact(tmp_path / "does_not_exist.json") is None


def test_evaluation_chart_endpoint_rejects_traversal_and_handles_missing():
    client = TestClient(app)
    resp = client.get("/api/model/evaluation-chart/..%2Fsecret.png")
    assert resp.status_code in (400, 404)
    resp_txt = client.get("/api/model/evaluation-chart/notes.txt")
    assert resp_txt.status_code == 400
    resp_ok = client.get("/api/model/evaluation-chart/roc_curve.png")
    if (Path(__file__).resolve().parents[2] / "docs" / "technical" / "evaluation" / "roc_curve.png").exists():
        assert resp_ok.status_code == 200
        assert resp_ok.headers["content-type"] == "image/png"
    else:
        assert resp_ok.status_code == 404
