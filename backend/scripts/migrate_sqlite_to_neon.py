"""
Migrate permitted, de-identified research records from local SQLite
(data/database/vigil.db) to Neon PostgreSQL (DIRECT_DATABASE_URL / DATABASE_URL).

Does NOT upload binary X-ray files or heatmaps into PostgreSQL.
Supports --dry-run (safe read-only inspection) and --apply.
"""
import argparse
import sys
from pathlib import Path
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.core.config import REPO_ROOT, settings
from app.models import AuditEvent, Examination, ModelMetadata, ModelPrediction, ReviewHistory


SENSITIVE_KEYS = ("ssn", "dob", "mrn", "patient_name", "address", "phone")


def _is_machine_local_path(p: str | None) -> bool:
    if not p:
        return False
    return p.startswith(("/Users/", "/home/", "C:\\", "D:\\")) or Path(p).is_absolute()


def _normalize_storage_ref(p: str | None) -> str | None:
    if not p:
        return None
    try:
        rel = Path(p).resolve().relative_to(REPO_ROOT.resolve())
        return rel.as_posix()
    except Exception:
        return p


def _check_sensitive_fields(exams: list[Examination]) -> list[str]:
    warnings: list[str] = []
    for ex in exams:
        combined = f"{ex.original_filename} {ex.dataset_name or ''} {ex.priority_reason or ''}".lower()
        for k in SENSITIVE_KEYS:
            if k in combined:
                warnings.append(f"{ex.case_code}: contains keyword '{k}'")
    return warnings


def run_migration(sqlite_path: Path, apply: bool = False) -> int:
    if not sqlite_path.exists():
        print(f"ERROR: Source SQLite database not found at {sqlite_path}")
        return 1

    pg_url = settings.effective_direct_database_url
    if not pg_url.startswith("postgresql"):
        print("ERROR: Neon PostgreSQL URL (DIRECT_DATABASE_URL or DATABASE_URL) is not configured.")
        return 1

    src_engine = create_engine(f"sqlite:///{sqlite_path.as_posix()}", future=True)
    dst_engine = create_engine(pg_url, pool_pre_ping=True, future=True)

    SrcSession = sessionmaker(bind=src_engine, future=True)
    DstSession = sessionmaker(bind=dst_engine, future=True)

    with SrcSession() as src, DstSession() as dst:
        # Verify destination connectivity
        dst.execute(text("SELECT 1"))

        src_exams = src.query(Examination).order_by(Examination.id.asc()).all()
        src_preds = src.query(ModelPrediction).order_by(ModelPrediction.id.asc()).all()
        src_revs = src.query(ReviewHistory).order_by(ReviewHistory.id.asc()).all()
        src_audits = src.query(AuditEvent).order_by(AuditEvent.id.asc()).all()
        src_metas = src.query(ModelMetadata).order_by(ModelMetadata.id.asc()).all()

        dst_exam_hashes = {row[0] for row in dst.execute(text("SELECT image_hash FROM examinations")).all()}
        dst_exam_ids = {row[0] for row in dst.execute(text("SELECT id FROM examinations")).all()}
        dst_pred_count = dst.execute(text("SELECT COUNT(*) FROM model_predictions")).scalar() or 0
        dst_rev_count = dst.execute(text("SELECT COUNT(*) FROM review_history")).scalar() or 0
        dst_audit_count = dst.execute(text("SELECT COUNT(*) FROM audit_events")).scalar() or 0
        dst_meta_count = dst.execute(text("SELECT COUNT(*) FROM model_metadata")).scalar() or 0

        sensitive_warnings = _check_sensitive_fields(src_exams)
        local_img_paths = sum(1 for ex in src_exams if _is_machine_local_path(ex.image_path))
        local_hm_paths = sum(1 for p in src_preds if _is_machine_local_path(p.heatmap_path))

        new_exams = [ex for ex in src_exams if ex.image_hash not in dst_exam_hashes and ex.id not in dst_exam_ids]
        skipped_exams = len(src_exams) - len(new_exams)

        print("=== VIGIL SQLite -> Neon PostgreSQL Migration Report ===")
        print(f"Mode: {'APPLY (WRITING TO NEON)' if apply else 'DRY-RUN (READ-ONLY)'}")
        print(f"Source SQLite: {sqlite_path.relative_to(REPO_ROOT)}")
        print(f"Source counts: exams={len(src_exams)}, predictions={len(src_preds)}, reviews={len(src_revs)}, audits={len(src_audits)}, model_meta={len(src_metas)}")
        print(f"Destination (before): exams={len(dst_exam_ids)}, predictions={dst_pred_count}, reviews={dst_rev_count}, audits={dst_audit_count}, model_meta={dst_meta_count}")
        print(f"To migrate: {len(new_exams)} new examination(s), {skipped_exams} duplicate(s) skipped")
        print(f"Sensitive metadata warnings: {len(sensitive_warnings)}")
        for w in sensitive_warnings:
            print(f"  [WARN] {w}")
        print(f"Machine-local paths detected (for future S3 migration): images={local_img_paths}, heatmaps={local_hm_paths}")

        if not apply:
            print("\nDry-run complete. No records were written to Neon PostgreSQL.")
            return 0

        if sensitive_warnings:
            print("ABORTING: Sensitive metadata keywords detected. Review before migrating.")
            return 2

        new_exam_ids = {ex.id for ex in new_exams}
        for ex in new_exams:
            dst.add(Examination(
                id=ex.id,
                case_code=ex.case_code,
                image_hash=ex.image_hash,
                image_path=_normalize_storage_ref(ex.image_path) or ex.image_path,
                original_filename=ex.original_filename,
                image_format=ex.image_format,
                width=ex.width,
                height=ex.height,
                contrast_std=ex.contrast_std,
                quality_warnings=ex.quality_warnings,
                source_type=ex.source_type,
                dataset_name=ex.dataset_name,
                ground_truth_label=ex.ground_truth_label,
                upload_timestamp=ex.upload_timestamp,
                review_status=ex.review_status,
                reviewed_at=ex.reviewed_at,
                bypass_count=ex.bypass_count,
                manual_priority=ex.manual_priority,
                priority_level=ex.priority_level,
                priority_reason=ex.priority_reason,
                priority_updated_at=ex.priority_updated_at,
                emergency_acknowledged_at=ex.emergency_acknowledged_at,
                priority_version=ex.priority_version,
                needs_manual_review=ex.needs_manual_review,
            ))
        dst.flush()

        for p in src_preds:
            if p.examination_id in new_exam_ids:
                dst.add(ModelPrediction(
                    id=p.id,
                    examination_id=p.examination_id,
                    model_name=p.model_name,
                    model_version=p.model_version,
                    device=p.device,
                    status=p.status,
                    error_message=p.error_message,
                    target_finding=p.target_finding,
                    pneumothorax_score=p.pneumothorax_score,
                    pathology_scores=p.pathology_scores,
                    model_evidence=p.model_evidence,
                    calibrated=p.calibrated,
                    inference_latency_ms=p.inference_latency_ms,
                    heatmap_path=_normalize_storage_ref(p.heatmap_path),
                    heatmap_status=p.heatmap_status,
                    tta_mean_score=p.tta_mean_score,
                    tta_std_score=p.tta_std_score,
                    tta_passes=p.tta_passes,
                    stability_label=p.stability_label,
                    shift_status=p.shift_status,
                    shift_distance=p.shift_distance,
                    shift_reference_size=p.shift_reference_size,
                    shift_threshold=p.shift_threshold,
                    created_at=p.created_at,
                ))

        for r in src_revs:
            if r.examination_id in new_exam_ids:
                dst.add(ReviewHistory(
                    id=r.id,
                    examination_id=r.examination_id,
                    action_type=r.action_type,
                    decision_reason=r.decision_reason,
                    displaced_case_codes=r.displaced_case_codes,
                    prior_bypass_count=r.prior_bypass_count,
                    wait_seconds=r.wait_seconds,
                    reviewed_at=r.reviewed_at,
                ))

        dst.commit()

        # Reset PostgreSQL sequences to MAX(id)
        for tbl in ("examinations", "model_predictions", "review_history", "audit_events", "model_metadata"):
            dst.execute(text(
                f"SELECT setval(pg_get_serial_sequence('{tbl}', 'id'), COALESCE((SELECT MAX(id) FROM {tbl}), 1), true)"
            ))
        dst.commit()
        print("Migration applied and PostgreSQL sequences synchronized.")
    return 0


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Migrate VIGIL SQLite records to Neon PostgreSQL.")
    parser.add_argument("--sqlite", type=Path, default=REPO_ROOT / "data" / "database" / "vigil.db")
    parser.add_argument("--apply", action="store_true", help="Write records to Neon (omit for dry-run).")
    args = parser.parse_args()
    raise SystemExit(run_migration(args.sqlite, apply=args.apply))
