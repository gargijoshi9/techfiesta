"""Backfill legacy local files for existing shared database examinations.

Dry-run default. Never deletes source files, matches the original by SHA-256,
never attaches a guessed foreign-laptop path, never changes review/ML records.
Run on the owner laptop with the original media directories configured.
"""
import argparse
from pathlib import Path
import sys
from collections import Counter

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from app.db.database import engine, SessionLocal
from app.models import Examination, AuditEvent
from app.utils.storage import (
    DB_PREFIX, read_local_media, read_media, save_media, validate_media,
    validate_storage, storage_mode, StorageError,
)


def migrate_case(db, exam, apply=False):
    """Return per-asset status; commit is the caller's responsibility."""
    result = {}
    for kind in ("image", "heatmap"):
        pred = exam.prediction
        if kind == "heatmap" and (not pred or pred.heatmap_status != "available"):
            result[kind] = "not_applicable"
            continue
        # Never attach an overlay when the linked original could not be verified.
        if kind == "heatmap" and result.get("image") not in ("shared", "ready", "copied"):
            result[kind] = "blocked_original"
            continue
        ref = exam.image_path if kind == "image" else pred.heatmap_path
        fmt = exam.image_format if kind == "image" else "PNG"
        digest = exam.image_hash if kind == "image" else None
        try:
            if not ref:
                raise StorageError("Missing media reference.")
            if ref.startswith(DB_PREFIX):
                read_media(db, exam.id, ref, kind, expected_hash=digest, expected_format=fmt)
                result[kind] = "shared"
                continue
            data = read_local_media(ref, kind)
            validate_media(data, kind, expected_hash=digest, expected_format=fmt)
            if apply:
                migrated = save_media(db, exam.id, kind, data, expected_hash=digest,
                                      expected_format=fmt, force_database=True)
                if kind == "image":
                    exam.image_path = migrated
                else:
                    pred.heatmap_path = migrated
                result[kind] = "copied"
            else:
                result[kind] = "ready"
        except StorageError:
            result[kind] = "missing_or_invalid"
    if apply and "copied" in result.values():
        db.add(AuditEvent(event_type="research_media_migrated", examination_id=exam.id,
                          case_code=exam.case_code, details=result.copy()))
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--apply", action="store_true", help="Copy verified files into the configured PostgreSQL database.")
    parser.add_argument("--confirm-deidentified", action="store_true",
                        help="Confirm every selected scan and associated metadata is approved de-identified research data.")
    parser.add_argument("--case-id", type=int, help="Process only this examination ID.")
    args = parser.parse_args()
    if args.apply and not args.confirm_deidentified:
        parser.error("--apply requires --confirm-deidentified")
    if engine.dialect.name != "postgresql" or storage_mode(engine.dialect.name) != "database":
        print("Refusing: configure PostgreSQL and STORAGE_BACKEND=database (or auto).")
        return 2
    try:
        validate_storage(engine)
        with SessionLocal() as db:
            q = select(Examination.id).order_by(Examination.id)
            if args.case_id is not None:
                q = q.where(Examination.id == args.case_id)
            ids = list(db.scalars(q))
    except (StorageError, SQLAlchemyError):
        print("Unable to check shared database. Verify connectivity and Alembic schema.")
        return 2
    if args.case_id is not None and not ids:
        print("Selected examination does not exist.")
        return 2
    totals = Counter()
    for case_id in ids:
        try:
            with SessionLocal() as db:
                q = select(Examination).where(Examination.id == case_id)
                if args.apply:
                    q = q.with_for_update()
                exam = db.scalar(q)
                if exam is None:
                    continue
                result = migrate_case(db, exam, args.apply)
                if args.apply:
                    db.commit()
                else:
                    db.rollback()
            totals.update(result.values())
            print(f"Examination {case_id}: image={result['image']}, heatmap={result['heatmap']}")
        except SQLAlchemyError:
            totals["database_error"] += 1
            print(f"Examination {case_id}: transaction failed; inspect connectivity/schema and retry.")
    print("APPLY" if args.apply else "DRY RUN (no writes)", dict(totals))
    print("Source files were retained.")
    return 1 if any(totals[k] for k in ("missing_or_invalid", "blocked_original", "database_error")) else 0


if __name__ == "__main__":
    raise SystemExit(main())
