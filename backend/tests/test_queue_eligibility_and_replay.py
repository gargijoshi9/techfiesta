from fastapi.testclient import TestClient

from app.main import app
from app.ml.model_agreement import evaluate_queue_eligibility
from app.services.queue_policy import QueueCase, choose, displaced_indices
from app.services.scheduler import _simulate_policy


def test_multiple_flagged_behind_routine_and_third_bypass_blocked():
    # Routine R1 at arrival 0, followed by 3 eligible flagged cases F1, F2, F3
    cases = [
        {"case_code": "R1", "flagged": False, "manual_priority": False},
        {"case_code": "F1", "flagged": True, "manual_priority": False},
        {"case_code": "F2", "flagged": True, "manual_priority": False},
        {"case_code": "F3", "flagged": True, "manual_priority": False},
    ]
    fifo_order, _, _ = _simulate_policy(cases, cap=0, threshold=0.5)
    flags_order, flags_b, _ = _simulate_policy(cases, cap=None, threshold=0.5)
    vigil_order, vigil_b, _ = _simulate_policy(cases, cap=2, threshold=0.5)

    assert fifo_order == ["R1", "F1", "F2", "F3"]
    assert flags_order == ["F1", "F2", "F3", "R1"]
    assert flags_b["R1"] == 3
    # Under VIGIL cap=2, F1 and F2 bypass R1 (bypasses=2), then R1 is protected so R1 precedes F3!
    assert vigil_order == ["F1", "F2", "R1", "F3"]
    assert vigil_b["R1"] == 2


def test_age_protection_and_emergency_urgent_overrides():
    now = 1000.0
    # R1 arrived > 600s ago (age-protected), F1 arrived recently, E1 is emergency, U1 is urgent
    pool = [
        QueueCase(code="R1", arrival=300.0, flagged=False, bypasses=0),
        QueueCase(code="F1", arrival=950.0, flagged=True, bypasses=0),
        QueueCase(code="U1", arrival=960.0, flagged=False, urgent=True),
        QueueCase(code="E1", arrival=970.0, flagged=False, emergency=True),
    ]
    idx, reason = choose(pool, now, "vigil", cap=2, max_wait=600.0)
    assert pool[idx].code == "E1" and reason == "emergency"
    pool.pop(idx)

    idx, reason = choose(pool, now, "vigil", cap=2, max_wait=600.0)
    assert pool[idx].code == "U1" and reason == "urgent"
    pool.pop(idx)

    # Now R1 is age-protected (1000 - 300 = 700 >= 600), so F1 cannot bypass R1
    idx, reason = choose(pool, now, "vigil", cap=2, max_wait=600.0)
    assert pool[idx].code == "R1" and reason == "waiting_time"


def test_identical_ordering_when_no_cases_qualify():
    cases = [
        {"case_code": "C1", "flagged": False, "manual_priority": False},
        {"case_code": "C2", "flagged": False, "manual_priority": False},
        {"case_code": "C3", "flagged": False, "manual_priority": False},
    ]
    fifo_order, _, _ = _simulate_policy(cases, cap=0, threshold=0.5)
    flags_order, _, _ = _simulate_policy(cases, cap=None, threshold=0.5)
    vigil_order, _, _ = _simulate_policy(cases, cap=2, threshold=0.5)
    assert fifo_order == flags_order == vigil_order == ["C1", "C2", "C3"]


def test_centralized_eligibility_separates_gates_and_reasons():
    ev_other_disagree = {
        "findings": {
            "Pneumothorax": {"status": "agreement"},
            "Edema": {"status": "disagreement"},
        }
    }
    live_res = evaluate_queue_eligibility(
        pneumothorax_score=0.65,
        threshold=0.50,
        prediction_status="available",
        region_confirmed_chest=True,
        quality_warnings=[],
        shift_status="Within reference",
        model_evidence=ev_other_disagree,
        needs_manual_review=True,
        mode="live_global",
    )
    assert not live_res["ai_promotion_eligible"]
    assert "Other finding disagreement" in live_res["blocked_reason"]

    # Research calibrated mode allows Pneumothorax promotion if Pneumothorax calibrated models agree & no shift/quality failure
    res_cal = evaluate_queue_eligibility(
        pneumothorax_score=0.65,
        threshold=0.50,
        prediction_status="available",
        region_confirmed_chest=True,
        quality_warnings=[],
        shift_status="Within reference",
        model_evidence=ev_other_disagree,
        needs_manual_review=False,
        mode="research_calibrated_pneumo",
        calibrated_primary=0.40,
        calibrated_secondary=0.35,
        calibrated_primary_threshold=0.1217,
        calibrated_secondary_threshold=0.1299,
    )
    assert res_cal["ai_promotion_eligible"]
    assert res_cal["blocked_reason"] is None

    # Distribution warning still blocks in research mode
    res_shift = evaluate_queue_eligibility(
        pneumothorax_score=0.65,
        threshold=0.50,
        prediction_status="available",
        region_confirmed_chest=True,
        quality_warnings=[],
        shift_status="Unfamiliarity warning",
        model_evidence=ev_other_disagree,
        mode="research_calibrated_pneumo",
        calibrated_primary=0.40,
        calibrated_secondary=0.35,
        calibrated_primary_threshold=0.1217,
        calibrated_secondary_threshold=0.1299,
    )
    assert not res_shift["ai_promotion_eligible"]
    assert res_shift["blocked_reason"] == "Distribution unfamiliarity warning"


def test_replay_endpoint_returns_consistent_schema():
    client = TestClient(app)
    resp = client.get("/api/queue/replay?split=demonstration&cap=2&mode=research_calibrated_pneumo")
    assert resp.status_code == 200
    data = resp.json()
    assert data["total_cases"] == 40
    assert data["replay_type"] == "retrospective_rank_replay"
    assert len(data["policies"]) == 3
    assert len(data["rows"]) == 40
    row0 = data["rows"][0]
    assert "positions_gained" in row0
    assert "blocked_reason" in row0
    assert "protection_reason" in row0


def test_reviewed_cases_excluded_from_displacement_and_reset_scoped():
    from datetime import datetime, timezone
    from sqlalchemy import create_engine
    from sqlalchemy.orm import sessionmaker
    from sqlalchemy.pool import StaticPool
    from app.db.database import Base
    from app.models import Examination, ModelPrediction
    from app.services.scheduler import perform_review

    eng = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=eng)
    Session = sessionmaker(bind=eng, autocommit=False, autoflush=False)
    db = Session()
    db.info["vigil_mode"] = "research"

    # EX1: already reviewed earlier (bypass_count=0), EX2: pending routine, EX3: pending flagged
    now = datetime.now(timezone.utc)
    ex1 = Examination(
        image_hash="h1", image_path="db://1", original_filename="a.png", image_format="PNG",
        width=224, height=224, source_type="sample", body_part="chest", region_source="sample_manifest",
        review_status="reviewed", reviewed_at=now, bypass_count=0,
    )
    ex2 = Examination(
        image_hash="h2", image_path="db://2", original_filename="b.png", image_format="PNG",
        width=224, height=224, source_type="sample", body_part="chest", region_source="sample_manifest",
        review_status="pending", bypass_count=0,
    )
    ex3 = Examination(
        image_hash="h3", image_path="db://3", original_filename="c.png", image_format="PNG",
        width=224, height=224, source_type="sample", body_part="chest", region_source="sample_manifest",
        review_status="pending", bypass_count=0,
    )
    db.add_all([ex1, ex2, ex3])
    db.flush()
    ex1.case_code, ex2.case_code, ex3.case_code = "EX-0001", "EX-0002", "EX-0003"
    for ex, cal in ((ex1, 0.05), (ex2, 0.05), (ex3, 0.40)):
        db.add(ModelPrediction(
            examination_id=ex.id, model_name="densenet121-res224-chex", model_version="v1", device="cpu",
            status="available", pneumothorax_score=cal, calibrated=False,
            model_evidence={"calibrated": {"primary_score": cal, "primary_threshold": 0.1217, "secondary_score": cal, "secondary_threshold": 0.1299}},
            shift_status="Within reference",
        ))
    db.commit()

    _, rev = perform_review(db, ex3.id, action_type="suggested_review")
    db.refresh(ex1)
    db.refresh(ex2)
    assert rev.displaced_case_codes == ["EX-0002"]
    assert ex1.bypass_count == 0
    assert ex2.bypass_count == 1
    db.close()

    # Reset demo cases must delete ONLY NIH ChestX-ray14 (demonstration) and preserve manual uploads
    from app.db.database import get_db

    def _override_db():
        s = Session()
        try:
            yield s
        finally:
            s.close()

    # Re-open a fresh session with 1 manual upload + 1 demo case
    s2 = Session()
    manual_ex = Examination(
        image_hash="h_manual", image_path="db://10", original_filename="manual.png", image_format="PNG",
        width=224, height=224, source_type="upload", body_part="chest", region_source="operator",
        dataset_name=None, review_status="pending", bypass_count=0,
    )
    demo_ex = Examination(
        image_hash="h_demo", image_path="db://11", original_filename="demo.png", image_format="PNG",
        width=224, height=224, source_type="sample", body_part="chest", region_source="sample_manifest",
        dataset_name="NIH ChestX-ray14 (demonstration)", review_status="pending", bypass_count=0,
    )
    s2.add_all([manual_ex, demo_ex])
    s2.flush()
    manual_ex.case_code, demo_ex.case_code = "EX-0100", "EX-0101"
    s2.commit()
    s2.close()

    app.dependency_overrides[get_db] = _override_db
    try:
        client = TestClient(app)
        resp_reset = client.post("/api/cases/reset-demo")
        assert resp_reset.status_code == 200
        assert resp_reset.json()["deleted_count"] == 1
        remaining = client.get("/api/cases").json()
        remaining_codes = {c["case_code"] for c in remaining}
        assert "EX-0100" in remaining_codes
        assert "EX-0101" not in remaining_codes
    finally:
        app.dependency_overrides.clear()

    # Missing shift_status must never be treated as Within reference
    res_unavail = evaluate_queue_eligibility(
        pneumothorax_score=0.5,
        threshold=0.5,
        prediction_status="available",
        region_confirmed_chest=True,
        shift_status="Unavailable",
        mode="research_calibrated_pneumo",
        calibrated_primary=0.40,
        calibrated_secondary=0.35,
        calibrated_primary_threshold=0.1217,
        calibrated_secondary_threshold=0.1299,
    )
    assert not res_unavail["ai_promotion_eligible"]
    assert res_unavail["blocked_reason"] == "Distribution shift evidence unavailable"
