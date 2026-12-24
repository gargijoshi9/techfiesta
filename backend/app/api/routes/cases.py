import csv
import json
from pathlib import Path
from typing import Optional
from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile
from fastapi.responses import Response
from sqlalchemy import text, delete
from sqlalchemy.orm import Session, joinedload
from sqlalchemy.exc import SQLAlchemyError

from ...core.config import REPO_ROOT, settings
from ...db.database import get_db
from ...models import AuditEvent, Examination, ModelPrediction, StoredMedia
from ...schemas import ExaminationOut, RegionUpdate, OverrideRequest, ReviewRequest, ReviewResultOut
from ...services.ingestion import ingest_radiograph_bytes, serialize_examination, analyze_region
from ...services.scheduler import perform_review, session_eligibility_mode
from ...services.clinical_triage import legacy_priority
from ...utils.image_validation import ImageValidationError, validate_and_decode_image
from ...ml.region_policy import BodyPart
from ...ml import regional_models
from ...utils.storage import (read_media, cleanup_local_media, delete_database_media,
                            StorageError, MediaMissing, MediaInvalid)

router = APIRouter(prefix="/api/cases", tags=["cases"])


@router.post("/upload", response_model=ExaminationOut)
async def upload_case(
    file: UploadFile = File(...),
    body_part: BodyPart = Form("unknown"),
    db: Session = Depends(get_db),
):
    raw = await file.read(settings.VIGIL_MAX_UPLOAD_BYTES + 1)
    try:
        exam, _ = ingest_radiograph_bytes(
            db=db,
            raw_bytes=raw,
            filename=file.filename or "upload.png",
            source_type="upload",
            body_part=body_part,
        )
    except ImageValidationError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from exc
    except StorageError as exc:
        db.rollback()
        raise HTTPException(503, str(exc)) from exc
    except SQLAlchemyError as exc:
        db.rollback()
        raise HTTPException(503, "Unable to store examination. Check database and media storage configuration.") from exc
    return serialize_examination(exam)


@router.post("/upload-batch")
async def upload_batch(
    files: list[UploadFile] = File(...),
    body_part: BodyPart = Form("unknown"),
    db: Session = Depends(get_db),
):
    results = []
    errors = []
    for f in files:
        raw = await f.read(settings.VIGIL_MAX_UPLOAD_BYTES + 1)
        try:
            exam, created = ingest_radiograph_bytes(
                db=db,
                raw_bytes=raw,
                filename=f.filename or "upload.png",
                source_type="upload",
                body_part=body_part,
            )
            results.append({"case_code": exam.case_code, "created": created, "id": exam.id})
        except ImageValidationError as exc:
            db.rollback()
            errors.append({"filename": f.filename, "status_code": exc.status_code, "detail": exc.detail})
        except (StorageError, SQLAlchemyError):
            db.rollback()
            errors.append({"filename": f.filename, "status_code": 503, "detail": "Unable to store examination."})
    return {"uploaded": len(results), "results": results, "errors": errors}


@router.post("/import-samples")
def import_real_samples(db: Session = Depends(get_db)):
    manifest_path = settings.VIGIL_DATA_DIR / "samples" / "manifest.json"
    if not manifest_path.exists():
        raise HTTPException(
            status_code=404,
            detail="No downloaded sample manifest found. Run backend/scripts/download_samples.py first.",
        )
    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Failed to read manifest: {exc}") from exc

    imported = 0
    skipped_duplicates = 0
    errors = []
    for entry in manifest.get("samples", []):
        if entry.get("split") not in ("sample", "evaluation", None):
            continue
        img_path = Path(entry["local_path"])
        if not img_path.is_absolute():
            img_path = settings.VIGIL_DATA_DIR.parent / img_path
        if not img_path.exists():
            errors.append({"file": str(img_path), "detail": "Missing file on disk"})
            continue
        try:
            _, created = ingest_radiograph_bytes(
                db=db,
                raw_bytes=img_path.read_bytes(),
                filename=img_path.name,
                source_type="sample",
                body_part="chest",
                dataset_name=entry.get("dataset_name"),
                ground_truth_label=entry.get("ground_truth_label"),
            )
            if created:
                imported += 1
            else:
                skipped_duplicates += 1
        except ImageValidationError as exc:
            db.rollback()
            errors.append({"file": img_path.name, "detail": exc.detail})
        except (StorageError, SQLAlchemyError):
            db.rollback()
            errors.append({"file": img_path.name, "detail": "Unable to store examination."})

    return {
        "imported": imported,
        "skipped_duplicates": skipped_duplicates,
        "errors": errors,
    }


@router.post("/import-demonstration")
def import_demonstration_cases(db: Session = Depends(get_db)):
    labels_csv = settings.VIGIL_DATA_DIR / "labelled" / "demonstration" / "labels.csv"
    if not labels_csv.exists():
        raise HTTPException(
            status_code=404,
            detail="Demonstration dataset not found at data/labelled/demonstration/labels.csv.",
        )
    with labels_csv.open("r", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))

    imported = 0
    skipped_duplicates = 0
    errors = []
    for r in rows:
        img_path = Path(r["local_path"])
        if not img_path.is_absolute():
            img_path = REPO_ROOT / img_path
        if not img_path.exists():
            errors.append({"file": str(img_path), "detail": "Missing file on disk"})
            continue
        try:
            gt_label = "Pneumothorax" if str(r.get("pneumothorax_binary")) == "1" else "No Pneumothorax"
            _, created = ingest_radiograph_bytes(
                db=db,
                raw_bytes=img_path.read_bytes(),
                filename=img_path.name,
                source_type="sample",
                body_part="chest",
                dataset_name="NIH ChestX-ray14 (demonstration)",
                ground_truth_label=gt_label,
            )
            if created:
                imported += 1
            else:
                skipped_duplicates += 1
        except ImageValidationError as exc:
            db.rollback()
            errors.append({"file": img_path.name, "detail": exc.detail})
        except (StorageError, SQLAlchemyError) as exc:
            db.rollback()
            errors.append({"file": img_path.name, "detail": f"Unable to store examination: {type(exc).__name__}"})

    return {
        "imported": imported,
        "skipped_duplicates": skipped_duplicates,
        "errors": errors,
    }


@router.post("/reset-demo")
def reset_demo_cases(db: Session = Depends(get_db)):
    """Remove ONLY records belonging to the 40-image NIH demonstration import."""
    demo_exams = (
        db.query(Examination)
        .filter(
            Examination.dataset_name == "NIH ChestX-ray14 (demonstration)",
            Examination.source_type == "sample",
        )
        .all()
    )
    if not demo_exams:
        return {"reset": True, "deleted_count": 0}

    demo_ids = [ex.id for ex in demo_exams]
    dialect = db.get_bind().dialect.name
    media_cleanup = [
        (ex.image_path, (ex.prediction.heatmap_path if ex.prediction else None))
        for ex in demo_exams
    ]
    from ...models import ReviewHistory
    db.execute(delete(AuditEvent).where(AuditEvent.examination_id.in_(demo_ids)))
    db.execute(delete(ReviewHistory).where(ReviewHistory.examination_id.in_(demo_ids)))
    db.execute(delete(StoredMedia).where(StoredMedia.examination_id.in_(demo_ids)))
    db.execute(delete(ModelPrediction).where(ModelPrediction.examination_id.in_(demo_ids)))
    db.execute(delete(Examination).where(Examination.id.in_(demo_ids)))
    db.commit()

    for img_path, hm_path in media_cleanup:
        cleanup_local_media(img_path, "image", dialect)
        if hm_path:
            cleanup_local_media(hm_path, "heatmap", dialect)
    return {"reset": True, "deleted_count": len(demo_ids)}


@router.get("", response_model=list[ExaminationOut])
def list_cases(
    status: Optional[str] = Query(default=None),
    search: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
):
    q = db.query(Examination).options(joinedload(Examination.prediction))
    if status in ("pending", "reviewed"):
        q = q.filter(Examination.review_status == status)
    if search:
        term = f"%{search.strip()}%"
        q = q.filter(
            (Examination.case_code.ilike(term))
            | (Examination.original_filename.ilike(term))
            | (Examination.dataset_name.ilike(term))
        )
    exams = q.order_by(Examination.upload_timestamp.asc(), Examination.id.asc()).all()
    return [serialize_examination(ex) for ex in exams]


@router.get("/{case_id}", response_model=ExaminationOut)
def get_case(case_id: int, db: Session = Depends(get_db)):
    exam = (
        db.query(Examination)
        .options(joinedload(Examination.prediction))
        .filter(Examination.id == case_id)
        .first()
    )
    if exam is None:
        raise HTTPException(status_code=404, detail="Examination not found.")
    return serialize_examination(exam)


def _read_media(db, exam, ref, kind):
    try:
        return read_media(db, exam.id, ref, kind,
                          expected_hash=exam.image_hash if kind == "image" else None,
                          expected_format=exam.image_format if kind == "image" else "PNG")
    except MediaMissing as exc:
        raise HTTPException(404, str(exc)) from exc
    except MediaInvalid as exc:
        raise HTTPException(409, str(exc)) from exc
    except (StorageError, SQLAlchemyError) as exc:
        raise HTTPException(503, "Media storage is temporarily unavailable.") from exc


def _stored_image(db, exam):
    data, _ = _read_media(db, exam, exam.image_path, "image")
    try:
        return validate_and_decode_image(data)
    except ImageValidationError as exc:
        raise HTTPException(409, "Stored radiograph missing or invalid.") from exc


def _media_response(data, content_type):
    return Response(content=data, media_type=content_type,
                    headers={"Cache-Control": "private, no-store",
                             "X-Content-Type-Options": "nosniff"})


@router.get("/{case_id}/anatomy-suggestion")
def suggest_anatomy(case_id: int, db: Session = Depends(get_db)):
    exam = db.get(Examination, case_id)
    if exam is None:
        raise HTTPException(404, "Examination not found.")
    return regional_models.predict(_stored_image(db, exam).pil_image, "anatomy")


@router.post("/{case_id}/region", response_model=ExaminationOut)
def update_region(case_id: int, body: RegionUpdate, db: Session = Depends(get_db)):
    if db.get_bind().dialect.name == "sqlite":
        db.execute(text("BEGIN IMMEDIATE"))
    exam = db.query(Examination).filter_by(id=case_id).with_for_update().first()
    if exam is None:
        raise HTTPException(404, "Examination not found.")
    if exam.review_status != "pending":
        raise HTTPException(409, "Reviewed examinations cannot be re-routed.")
    if exam.region_version != body.expected_version:
        raise HTTPException(409, "Anatomy changed. Refresh and try again.")
    if not body.reason.strip():
        raise HTTPException(422, "Reason required.")
    validated = _stored_image(db, exam)
    previous_part, previous_source = exam.body_part, exam.region_source
    old_heatmap = exam.prediction.heatmap_path if exam.prediction else None
    exam.body_part = body.body_part
    exam.region_source = "unassigned" if body.body_part == "unknown" else "operator"
    exam.region_version += 1
    dialect = db.get_bind().dialect.name
    new_pred = None
    try:
        new_pred = analyze_region(db, exam, validated)
        if exam.prediction is not None:
            exam.prediction = None
            db.flush()
        exam.prediction = new_pred
        if old_heatmap != new_pred.heatmap_path:
            delete_database_media(db, exam.id, old_heatmap, "heatmap")
        db.add(AuditEvent(event_type="examination_region_updated", examination_id=exam.id,
            case_code=exam.case_code, details={"previous_body_part": previous_part,
            "previous_source": previous_source, "body_part": exam.body_part,
            "reason": body.reason.strip(), "version": exam.region_version,
            "inference_status": new_pred.status}))
        db.flush()
    except (StorageError, SQLAlchemyError) as exc:
        db.rollback()
        if new_pred is not None:
            cleanup_local_media(new_pred.heatmap_path, "heatmap", dialect)
        raise HTTPException(503, "Unable to store updated examination.") from exc
    except Exception:
        db.rollback()
        if new_pred is not None:
            cleanup_local_media(new_pred.heatmap_path, "heatmap", dialect)
        raise
    db.commit()
    if old_heatmap != new_pred.heatmap_path:
        cleanup_local_media(old_heatmap, "heatmap", dialect)
    db.refresh(exam)
    return serialize_examination(exam)


@router.get("/{case_id}/image")
def get_case_image(case_id: int, db: Session = Depends(get_db)):
    exam = db.query(Examination).filter(Examination.id == case_id).first()
    if exam is None:
        raise HTTPException(status_code=404, detail="Examination not found.")
    data, content_type = _read_media(db, exam, exam.image_path, "image")
    return _media_response(data, content_type)


@router.get("/{case_id}/heatmap")
def get_case_heatmap(case_id: int, db: Session = Depends(get_db)):
    pred = db.query(ModelPrediction).filter(ModelPrediction.examination_id == case_id).first()
    if pred is None or pred.examination.region_source == "legacy_unconfirmed" or pred.heatmap_status != "available" or not pred.heatmap_path:
        raise HTTPException(status_code=404, detail="Grad-CAM heatmap unavailable for this examination.")
    data, content_type = _read_media(db, pred.examination, pred.heatmap_path, "heatmap")
    return _media_response(data, content_type)


@router.post("/{case_id}/review", response_model=ReviewResultOut)
def review_case(case_id: int, body: ReviewRequest = ReviewRequest(), db: Session = Depends(get_db)):
    action = body.action_type
    if action not in ("suggested_review", "manual_override"):
        raise HTTPException(status_code=422, detail="Invalid review action.")
    try:
        target, rev = perform_review(db, case_id, action_type=action, custom_reason=body.notes)
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc

    return ReviewResultOut(
        reviewed_case_code=target.case_code,
        action_type=rev.action_type,
        decision_reason=rev.decision_reason,
        displaced_case_codes=rev.displaced_case_codes or [],
        prior_bypass_count=rev.prior_bypass_count,
        wait_seconds=rev.wait_seconds,
        reviewed_at=rev.reviewed_at,
    )


@router.post("/{case_id}/override")
def override_case(case_id: int, body: OverrideRequest, db: Session = Depends(get_db)):
    exam = db.query(Examination).filter(Examination.id == case_id).first()
    if exam is None:
        raise HTTPException(status_code=404, detail="Examination not found.")

    if body.manual_priority is not None:
        if body.review_now:
            raise HTTPException(status_code=422, detail="Set priority and review separately.")
        try:
            exam = legacy_priority(db, case_id, body.manual_priority,
                                   body.reason or "Legacy clinician priority toggle")
        except LookupError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc
        return serialize_examination(exam)

    if body.review_now:
        try:
            target, rev = perform_review(
                db,
                case_id,
                action_type="manual_override",
                custom_reason=body.reason or "Clinician override",
            )
            return {
                "case_code": target.case_code,
                "reviewed": True,
                "decision_reason": rev.decision_reason,
            }
        except ValueError as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc

    return serialize_examination(exam)


def _delete_examination(db, exam):
    paths = (exam.image_path, exam.prediction.heatmap_path if exam.prediction else None)
    # Explicit removal also works on legacy SQLite engines with FK checks off.
    db.execute(delete(StoredMedia).where(StoredMedia.examination_id == exam.id))
    db.delete(exam)
    return paths


def _cleanup_paths(paths, dialect):
    for image, heatmap in paths:
        cleanup_local_media(image, "image", dialect)
        cleanup_local_media(heatmap, "heatmap", dialect)


@router.delete("/{case_id}")
def delete_case(case_id: int, db: Session = Depends(get_db)):
    dialect = db.get_bind().dialect.name
    if dialect == "sqlite":
        db.execute(text("BEGIN IMMEDIATE"))
    exam = db.query(Examination).filter(Examination.id == case_id).with_for_update().first()
    if exam is None:
        raise HTTPException(404, "Examination not found.")
    code = exam.case_code
    paths = _delete_examination(db, exam)
    db.add(AuditEvent(event_type="examination_deleted", examination_id=case_id, case_code=code, details={}))
    db.commit()
    _cleanup_paths([paths], dialect)
    return {"deleted": code}


@router.delete("")
def clear_all_cases(db: Session = Depends(get_db)):
    dialect = db.get_bind().dialect.name
    if dialect == "sqlite":
        db.execute(text("BEGIN IMMEDIATE"))
    exams = db.query(Examination).order_by(Examination.id).with_for_update().all()
    count = len(exams)
    paths = [_delete_examination(db, ex) for ex in exams]
    db.add(AuditEvent(event_type="research_data_cleared", details={"deleted_count": count}))
    db.commit()
    _cleanup_paths(paths, dialect)
    return {"deleted_count": count}
