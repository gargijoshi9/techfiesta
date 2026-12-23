# Neon PostgreSQL Setup & Migration Guide

VIGIL uses **Neon PostgreSQL** with SQLAlchemy 2.0 + `psycopg` (v3) for shared runtime persistence and **Alembic** for schema migrations. Local SQLite (`data/database/vigil.db`) remains supported for offline development and isolated tests.

## 1. Environment Variables (`backend/.env`)
Copy `backend/.env.example` to `backend/.env` and set your Neon credentials:
```env
# Pooled Neon URL for FastAPI runtime
DATABASE_URL=postgresql://USER:PASSWORD@EP-POOLER.REGION.aws.neon.tech/neondb?sslmode=require

# Direct Neon URL for Alembic migrations
DIRECT_DATABASE_URL=postgresql://USER:PASSWORD@EP-DIRECT.REGION.aws.neon.tech/neondb?sslmode=require

# Storage backend ("local" active; "s3" prepared for future AWS S3)
STORAGE_BACKEND=local
```
- `app/core/config.py` automatically converts `postgres://` or `postgresql://` to `postgresql+psycopg://` while preserving `sslmode=require` and all Neon query parameters.
- If `DATABASE_URL` is configured and Neon is unreachable, startup fails explicitly (no silent fallback to SQLite).
- To run against local SQLite explicitly (e.g. offline or isolated tests), set `VIGIL_DB_URL=sqlite:///...`.

## 2. Database Migrations (Alembic)
All Alembic commands automatically read `DIRECT_DATABASE_URL`:
```bash
cd backend

# Check current revision
.venv/bin/alembic current

# Apply migrations to a fresh Neon database or branch
.venv/bin/alembic upgrade head

# Verify model/schema parity
.venv/bin/alembic check
```

## 3. Migrating Existing Local SQLite Data
Always run a read-only dry-run first:
```bash
# Dry-run report (no writes)
backend/.venv/bin/python backend/scripts/migrate_sqlite_to_neon.py

# Apply migration after reviewing the dry-run report
backend/.venv/bin/python backend/scripts/migrate_sqlite_to_neon.py --apply
```
- Binary radiographs and heatmaps are **not** stored in PostgreSQL; machine-local paths are flagged for future AWS S3 migration (`STORAGE_BACKEND=s3`).

## 4. Team Member & Deployment Setup
1. Each teammate copies `backend/.env.example` to `backend/.env` and adds the shared or branched `DATABASE_URL` and `DIRECT_DATABASE_URL`.
2. Run `./scripts/setup.sh` (macOS/Linux) or `.\scripts\setup.ps1` (Windows).
3. Start the app with `./scripts/run_dev.sh` or `.\scripts\run_dev.ps1`.

## 5. Troubleshooting
- **SSL errors**: Ensure `?sslmode=require` is preserved on both `DATABASE_URL` and `DIRECT_DATABASE_URL`.
- **Migration hangs / lock issues**: Confirm `DIRECT_DATABASE_URL` points to the **non-pooled** (`-pooler` omitted) Neon host.
- **Connection pool**: Runtime uses `pool_pre_ping=True`, `pool_size=5`, `max_overflow=10`, `pool_recycle=300`.
