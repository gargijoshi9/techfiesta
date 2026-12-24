from pathlib import Path
from datetime import datetime, timezone
from typing import Optional
from sqlalchemy.orm import Session

from ..core.config import settings
from ..models import AuditEvent, Examination, ModelPrediction
from ..schemas import ExaminationOut, ModelPredictionOut
from ..utils.image_validation import ImageValidationError, validate_and_decode_image
from ..utils.storage import cleanup_local_media, save_heatmap_image, save_media, storage_mode, DB_PREFIX, StorageError, read_media
from ..ml.distribution_shift import check_distribution_shift
from ..ml.gradcam import generate_gradcam_overlay
from ..ml.inference import model_service
from ..ml.model_agreement import evaluate_queue_eligibility
from ..ml.preprocessing import preprocess_radiograph
from .scheduler import compute_wait_seconds, examination_eligibility, protection_reason
from .clinical_priority import effective_level, review_advisories
from ..ml.uncertainty import estimate_uncertainty_tta
from ..ml.region_policy import BODY_PARTS, chest_route
from ..ml import regional_models


def serialize_examination(
    exam: Examination,
    now: Optional[datetime] = None,
    mode: str = "live_global",
) -> ExaminationOut:
    now = now or datetime.now(timezone.utc)
    protected = protection_reason(exam, now, mode=mode)
    elig = examination_eligibility(exam, settings.VIGIL_FLAG_THRESHOLD, mode=mode)
    pred_out = None
    if exam.prediction is not None and exam.region_source != "legacy_unconfirmed":
        p = exam.prediction
        cal_info = ((p.model_evidence or {}).get("calibrated") or {})
        suffix = "?worklist_mode=research" if mode == "research_calibrated_pneumo" else ""
        pred_out = ModelPredictionOut(
            model_name=p.model_name,
            model_version=p.model_version,
            device=p.device,
            status=p.status,
            error_message=p.error_message,
            target_finding=p.target_finding,
            pneumothorax_score=p.pneumothorax_score,
            calibrated_pneumothorax_score=cal_info.get("primary_score"),
            calibration_version=cal_info.get("version"),
            pathology_scores=p.pathology_scores or {},
            model_evidence=p.model_evidence,
            calibrated=p.calibrated,
            inference_latency_ms=p.inference_latency_ms,
            heatmap_status=p.heatmap_status,
            heatmap_url=f"/api/cases/{exam.id}/heatmap{suffix}" if p.heatmap_path and p.heatmap_status == "available" else None,
            tta_mean_score=p.tta_mean_score,
            tta_std_score=p.tta_std_score,
            tta_passes=p.tta_passes,
            stability_label=p.stability_label,
            shift_status=p.shift_status,
            shift_distance=p.shift_distance,
            shift_reference_size=p.shift_reference_size,
            shift_threshold=p.shift_threshold,
            reference_version=p.reference_version or ("v1" if p.shift_reference_size == 8 else None),
        )

    return ExaminationOut(
        id=exam.id,
        case_code=exam.case_code or f"EX-{exam.id:04d}",
        image_hash=exam.image_hash,
        original_filename=exam.original_filename,
        image_format=exam.image_format,
        width=exam.width,
        height=exam.height,
        contrast_std=exam.contrast_std,
        quality_warnings=exam.quality_warnings or [],
        source_type=exam.source_type,
        body_part=exam.body_part, region_source=exam.region_source, region_version=exam.region_version,
        dataset_name=exam.dataset_name,
        ground_truth_label=exam.ground_truth_label,
        upload_timestamp=exam.upload_timestamp,
        review_status=exam.review_status,
        reviewed_at=exam.reviewed_at,
        bypass_count=exam.bypass_count,
        manual_priority=effective_level(exam.priority_level, exam.manual_priority) == "emergency",
        priority_level=effective_level(exam.priority_level, exam.manual_priority),
        priority_reason=exam.priority_reason,
        priority_updated_at=exam.priority_updated_at,
        emergency_acknowledged_at=exam.emergency_acknowledged_at,
        priority_version=exam.priority_version,
        review_advisories=(review_advisories(exam.prediction, exam.quality_warnings, exam.needs_manual_review)
            if chest_route(exam.body_part, exam.region_source) else [*(exam.quality_warnings or []), "Manual review: anatomy unconfirmed or regional research model not clinically validated"]),
        needs_manual_review=elig["manual_review_required"],
        wait_seconds=compute_wait_seconds(exam, now),
        is_protected=protected is not None,
        protection_reason=protected,
        is_flagged=elig["ai_promotion_eligible"],
        eligibility_mode=mode,
        eligibility_reason=elig["blocked_reason"],
        image_url=f"/api/cases/{exam.id}/image{'?worklist_mode=research' if mode == 'research_calibrated_pneumo' else ''}",
        prediction=pred_out,
    )


def ingest_radiograph_bytes(
    db: Session,
    raw_bytes: bytes,
    filename: str,
    source_type: str = "upload",
    dataset_name: Optional[str] = None,
    ground_truth_label: Optional[str] = None,
    body_part: str = "unknown",
    run_tta: bool = True,
    run_gradcam: bool = True,
) -> tuple[Examination, bool]:
    """
    Validate, store, run real TorchXRayVision inference, Grad-CAM, TTA uncertainty,
    and distribution shift check, then persist to the configured database.
    Returns (Examination, created_new).
    """
    if body_part not in BODY_PARTS:
        raise ValueError("Unsupported body part.")
    validated = validate_and_decode_image(raw_bytes)

    existing = db.query(Examination).filter(Examination.image_hash == validated.image_hash).first()
    if existing is not None:
        if storage_mode(db.get_bind().dialect.name) == "database":
            if not existing.image_path.startswith(DB_PREFIX):
                raise StorageError("This examination already exists but its image requires shared storage migration.")
            read_media(db, existing.id, existing.image_path, "image",
                       expected_hash=existing.image_hash, expected_format=existing.image_format)
        return existing, False

    exam = Examination(
        image_hash=validated.image_hash,
        image_path="pending",
        original_filename=Path(filename).name[:250],
        image_format=validated.image_format,
        width=validated.width,
        height=validated.height,
        contrast_std=validated.contrast_std,
        quality_warnings=validated.quality_warnings,
        source_type=source_type,
        body_part=body_part,
        region_source=("unassigned" if body_part == "unknown" else "sample_manifest" if source_type == "sample" else "operator"),
        dataset_name=dataset_name,
        ground_truth_label=ground_truth_label,
        review_status="pending",
        bypass_count=0,
        manual_priority=False,
        needs_manual_review=False,
    )
    dialect = db.get_bind().dialect.name
    image_ref = None
    pred = None
    try:
        db.add(exam)
        db.flush()
        exam.case_code = f"EX-{exam.id:04d}"
        image_ref = save_media(db, exam.id, "image", raw_bytes,
                               expected_hash=validated.image_hash,
                               expected_format=validated.image_format)
        exam.image_path = image_ref
        pred = analyze_region(db, exam, validated, run_tta, run_gradcam)
        db.add(pred)
        db.add(AuditEvent(event_type="examination_ingested", examination_id=exam.id,
                          case_code=exam.case_code, details={
            "source_type": source_type, "dataset_name": dataset_name, "body_part": body_part,
            "inference_status": pred.status, "pneumothorax_score": pred.pneumothorax_score,
            "heatmap_status": pred.heatmap_status, "shift_status": pred.shift_status,
            "model_comparison_review_reasons": (pred.model_evidence or {}).get("review_reasons", []),
        }))
        db.flush()
    except Exception:
        db.rollback()
        cleanup_local_media(image_ref, "image", dialect)
        if pred is not None:
            cleanup_local_media(pred.heatmap_path, "heatmap", dialect)
        raise
    # Keep local files if commit outcome is ambiguous; never delete a potentially
    # committed image. Database mode is fully transactional.
    db.commit()
    db.refresh(exam)
    return exam, True


def analyze_region(db, exam, validated, run_tta=True, run_gradcam=True):
    if not chest_route(exam.body_part, exam.region_source):
        exam.needs_manual_review = True
        part = exam.body_part
        if part in ("unknown", "chest"):
            result = {"status": "unavailable", "message": "Confirm the anatomical region first.", "scores": {}}
        else:
            result = regional_models.predict(validated.pil_image, part)
        score = result["scores"].get("abnormal")
        return ModelPrediction(
            examination_id=exam.id, model_name=f"resnet18-{part}" if part not in ("unknown", "chest") else "unassigned",
            model_version=result.get("version", "unavailable"), device="cpu",
            status=result["status"], error_message=result.get("message"),
            target_finding="Abnormality" if part not in ("unknown", "chest") else "Not assigned",
            pneumothorax_score=None, pathology_scores={"Abnormality": score} if score is not None else {},
            calibrated=False, inference_latency_ms=result.get("latency_ms"),
            model_evidence=None,
            heatmap_status="unavailable", shift_status="Not applicable", shift_reference_size=0,
        )
    exam.needs_manual_review = False
    # Preprocess and run real inference
    prep = preprocess_radiograph(validated.pil_image)
    inf = model_service.predict(prep)
    evidence = model_service.compare(validated.pil_image, inf)

    heatmap_path_str: Optional[str] = None
    heatmap_status = "unavailable"
    overlay = None
    tta_mean = None
    tta_std = None
    tta_passes = None
    stability_label = None

    if inf.status == "available":
        if run_gradcam:
            overlay, hm_status = generate_gradcam_overlay(model_service, validated.pil_image, prep, "Pneumothorax")
            heatmap_status = hm_status
        if run_tta:
            tta = estimate_uncertainty_tta(model_service, prep, "Pneumothorax")
            tta_mean = tta.tta_mean_score
            tta_std = tta.tta_std_score
            tta_passes = tta.tta_passes
            stability_label = tta.stability_label
        shift = check_distribution_shift(inf.embedding)
    else:
        exam.needs_manual_review = True
        shift = check_distribution_shift(None)

    if (evidence["review_reasons"] or validated.quality_warnings
            or stability_label in (None, "Unstable", "Unavailable")
            or shift.status != "Within reference"):
        exam.needs_manual_review = True

    cal_info = evidence.get("calibrated") or {}
    evidence["eligibility"] = {
        "live_global": evaluate_queue_eligibility(
            pneumothorax_score=inf.pneumothorax_score,
            threshold=settings.VIGIL_FLAG_THRESHOLD,
            prediction_status=inf.status,
            region_confirmed_chest=True,
            quality_warnings=validated.quality_warnings,
            shift_status=shift.status,
            model_evidence=evidence,
            needs_manual_review=bool(exam.needs_manual_review),
            mode="live_global",
        ),
        "research_calibrated_pneumo": evaluate_queue_eligibility(
            pneumothorax_score=inf.pneumothorax_score,
            threshold=settings.VIGIL_FLAG_THRESHOLD,
            prediction_status=inf.status,
            region_confirmed_chest=True,
            quality_warnings=validated.quality_warnings,
            shift_status=shift.status,
            model_evidence=evidence,
            needs_manual_review=False,
            mode="research_calibrated_pneumo",
            calibrated_primary=cal_info.get("primary_score"),
            calibrated_secondary=cal_info.get("secondary_score"),
            calibrated_primary_threshold=cal_info.get("primary_threshold"),
            calibrated_secondary_threshold=cal_info.get("secondary_threshold"),
        ),
    }

    if overlay is not None and heatmap_status == "available":
        heatmap_path_str = save_heatmap_image(db, exam.id, overlay)
    elif heatmap_status == "available":
        heatmap_status = "unavailable"

    pred = ModelPrediction(
        examination_id=exam.id,
        model_name=inf.model_name,
        model_version=inf.model_version,
        device=inf.device,
        status=inf.status,
        error_message=inf.error_message,
        target_finding="Pneumothorax",
        pneumothorax_score=inf.pneumothorax_score,
        pathology_scores=inf.pathology_scores,
        model_evidence=evidence,
        calibrated=inf.calibrated,
        inference_latency_ms=inf.latency_ms,
        heatmap_path=heatmap_path_str,
        heatmap_status=heatmap_status,
        tta_mean_score=tta_mean,
        tta_std_score=tta_std,
        tta_passes=tta_passes,
        stability_label=stability_label,
        shift_status=shift.status,
        shift_distance=shift.distance,
        shift_reference_size=shift.reference_size,
        shift_threshold=shift.threshold,
        reference_version=shift.reference_version,
    )
    return pred

