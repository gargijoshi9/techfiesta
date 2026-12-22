import json
from pathlib import Path
from typing import Optional
from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session, joinedload

from ...core.config import settings
from ...db.database import get_db
from ...models import AuditEvent, Examination, ModelPrediction
from ...schemas import ExaminationOut, OverrideRequest, ReviewRequest, ReviewResultOut
from ...services.ingestion import ingest_radiograph_bytes, serialize_examination
from ...services.scheduler import perform_review
from ...services.clinical_triage import legacy_priority
from ...utils.image_validation import ImageValidationError
from ...utils.storage import remove_file_if_exists

router = APIRouter(prefix="/api/cases", tags=["cases"])


@router.post("/upload", response_model=ExaminationOut)
async def upload_case(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
):
    raw = await file.read()
    try:
        exam, _ = ingest_radiograph_bytes(
            db=db,
            raw_bytes=raw,
            filename=file.filename or "upload.png",
            source_type="upload",
        )
    except ImageValidationError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from exc
    return serialize_examination(exam)


@router.post("/upload-batch")
async def upload_batch(
    files: list[UploadFile] = File(...),
    db: Session = Depends(get_db),
):
    results = []
    errors = []
    for f in files:
        raw = await f.read()
        try:
            exam, created = ingest_radiograph_bytes(
                db=db,
                raw_bytes=raw,
                filename=f.filename or "upload.png",
                source_type="upload",
            )
            results.append({"case_code": exam.case_code, "created": created, "id": exam.id})
        except ImageValidationError as exc:
            errors.append({"filename": f.filename, "status_code": exc.status_code, "detail": exc.detail})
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
                dataset_name=entry.get("dataset_name"),
                ground_truth_label=entry.get("ground_truth_label"),
            )
            if created:
                imported += 1
            else:
                skipped_duplicates += 1
        except ImageValidationError as exc:
            errors.append({"file": img_path.name, "detail": exc.detail})

    return {
        "imported": imported,
        "skipped_duplicates": skipped_duplicates,
        "errors": errors,
    }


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


@router.get("/{case_id}/image")
def get_case_image(case_id: int, db: Session = Depends(get_db)):
    exam = db.query(Examination).filter(Examination.id == case_id).first()
    if exam is None:
        raise HTTPException(status_code=404, detail="Examination not found.")
    p = Path(exam.image_path)
    if not p.exists():
        raise HTTPException(status_code=404, detail="Image file missing on disk.")
    media = "image/png" if exam.image_format.upper() == "PNG" else "image/jpeg"
    return FileResponse(p, media_type=media)


@router.get("/{case_id}/heatmap")
def get_case_heatmap(case_id: int, db: Session = Depends(get_db)):
    pred = db.query(ModelPrediction).filter(ModelPrediction.examination_id == case_id).first()
    if pred is None or pred.heatmap_status != "available" or not pred.heatmap_path:
        raise HTTPException(status_code=404, detail="Grad-CAM heatmap unavailable for this examination.")
    p = Path(pred.heatmap_path)
    if not p.exists():
        raise HTTPException(status_code=404, detail="Heatmap file missing on disk.")
    return FileResponse(p, media_type="image/png")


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


@router.delete("/{case_id}")
def delete_case(case_id: int, db: Session = Depends(get_db)):
    exam = db.query(Examination).options(joinedload(Examination.prediction)).filter(Examination.id == case_id).first()
    if exam is None:
        raise HTTPException(status_code=404, detail="Examination not found.")
    code = exam.case_code
    remove_file_if_exists(exam.image_path)
    if exam.prediction:
        remove_file_if_exists(exam.prediction.heatmap_path)
    db.delete(exam)
    db.add(AuditEvent(event_type="examination_deleted", examination_id=case_id, case_code=code, details={}))
    db.commit()
    return {"deleted": code}


@router.delete("")
def clear_all_cases(db: Session = Depends(get_db)):
    exams = db.query(Examination).options(joinedload(Examination.prediction)).all()
    count = len(exams)
    for ex in exams:
        remove_file_if_exists(ex.image_path)
        if ex.prediction:
            remove_file_if_exists(ex.prediction.heatmap_path)
        db.delete(ex)
    db.add(AuditEvent(event_type="research_data_cleared", details={"deleted_count": count}))
    db.commit()
    return {"deleted_count": count}
