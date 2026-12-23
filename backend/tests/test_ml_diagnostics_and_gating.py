import sys
from pathlib import Path
import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.ml.inference import TARGET_PATHOLOGIES
from app.ml.model_agreement import (
    FINDINGS,
    build_model_evidence,
    classify_reliability_gates,
    experimental_finding_specific_eligible,
    valid_score,
)
from app.ml.preprocessing import preprocess_radiograph


def test_preprocessing_shapes_and_normalization():
    arr = np.linspace(0, 255, 400 * 300, dtype=np.uint8).reshape(300, 400)
    im = Image.fromarray(arr, mode="L")
    prep224 = preprocess_radiograph(im, 224)
    prep512 = preprocess_radiograph(im, 512)

    assert tuple(prep224.tensor.shape) == (1, 1, 224, 224)
    assert tuple(prep512.tensor.shape) == (1, 1, 512, 512)
    assert prep224.crop_side == 300
    assert prep224.crop_top == 0
    assert prep224.crop_left == 50
    assert float(prep224.tensor.min()) >= -1024.0
    assert float(prep224.tensor.max()) <= 1024.0


def test_pathology_mapping_and_score_validation():
    assert ("Pneumothorax", "Pneumothorax") in TARGET_PATHOLOGIES
    assert ("Effusion", "Pleural Effusion") in TARGET_PATHOLOGIES
    assert ("Edema", "Edema") in TARGET_PATHOLOGIES
    assert FINDINGS == ("Pneumothorax", "Pleural Effusion", "Edema")

    assert valid_score(0.0) is True
    assert valid_score(0.5059) is True
    assert valid_score(1.0) is True
    assert valid_score(-0.01) is False
    assert valid_score(1.01) is False
    assert valid_score(float("nan")) is False


def test_missing_evidence_and_gating_separation():
    gates_missing = classify_reliability_gates(
        quality_warnings=[],
        region_confirmed_chest=True,
        shift_status="Within reference",
        model_evidence=None,
        prediction_status="available",
    )
    assert gates_missing["missing_prediction_evidence"] is True
    assert experimental_finding_specific_eligible(
        pneumothorax_score=0.80, threshold=0.50, gates=gates_missing
    ) is False

    # Unrelated Edema disagreement should NOT block experimental Pneumothorax eligibility
    ev_edema_only = build_model_evidence(
        {"name": "m1", "status": "available", "scores": {"Pneumothorax": 0.62, "Pleural Effusion": 0.10, "Edema": 0.65}},
        [{"name": "m2", "status": "available", "scores": {"Pneumothorax": 0.58, "Pleural Effusion": 0.12, "Edema": 0.05}}],
    )
    assert "Edema: disagreement" in ev_edema_only["review_reasons"]
    gates_edema = classify_reliability_gates(
        quality_warnings=[],
        region_confirmed_chest=True,
        shift_status="Within reference",
        model_evidence=ev_edema_only,
        prediction_status="available",
    )
    assert gates_edema["other_pathology_disagreement"] is True
    assert gates_edema["pneumothorax_disagreement"] is False
    assert experimental_finding_specific_eligible(
        pneumothorax_score=0.62, threshold=0.50, gates=gates_edema
    ) is True

    # Distribution unfamiliarity warning must block experimental promotion
    gates_shift = classify_reliability_gates(
        quality_warnings=[],
        region_confirmed_chest=True,
        shift_status="Unfamiliarity warning",
        model_evidence=ev_edema_only,
        prediction_status="available",
    )
    assert gates_shift["distribution_unfamiliar"] is True
    assert experimental_finding_specific_eligible(
        pneumothorax_score=0.62, threshold=0.50, gates=gates_shift
    ) is False


def test_reference_version_selection():
    from app.ml.distribution_shift import get_reference_info

    v1 = get_reference_info("v1")
    v2 = get_reference_info("v2")
    assert v1["version"] == "v1"
    assert v1["size"] == 8
    assert v1["threshold"] == 0.3198
    assert v2["version"] == "v2"
    assert v2["size"] == 100
    assert v2["threshold"] == 0.1601
