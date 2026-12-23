# Phase 6 — Shared X-ray and heatmap storage

Base: gargijoshi9/techfiesta, commit 110a645f4c36369c645f4206118ef5fec7629dbe, with the earlier clinical UI export compatible. This ZIP changes backend storage, not ML models, queue rules or the frontend.

## Design
- `STORAGE_BACKEND=auto`: PostgreSQL -> database; SQLite -> local. Explicit `database` stores media bytes in either configured database; explicit `local` is laptop-only. No S3 or new provider/dependencies.
- `stored_media` stores original file bytes and PNG overlay bytes, SHA-256, byte count, MIME and owning examination ID. Media is loaded separately, not included in examination listing queries. References are opaque `db://<id>` or `local://<filename>`, not public URLs. PostgreSQL uses BYTEA.
- Each upload commits its examination, prediction, audit event and shared media together. Region reanalysis replaces the linked overlay transactionally. Deletion removes binary rows in the same transaction. Local filesystem operations are separate from SQL transactions: new files are cleaned up on pre-commit failures, old managed files after success; ambiguous commit outcomes can leave retained files. Legacy files are intentionally never deleted.
- Original integrity and format checked on read; heatmap integrity checked against its stored checksum. API returns actual bytes, no-store and nosniff. No remote URL fetching, arbitrary path reads or foreign filename guessing. Storage failure never falls back to laptop storage.
- Original max 10 MiB (existing config), overlay max 25 MiB by default. This is a small research prototype; database bytes and network transfer consume Neon storage/bandwidth, and large-scale object storage would be preferable. No rate limits, quotas beyond per-file limit, authentication or production patient-data security are added.

## 1. Install
Stop both servers and ask the teammate to stop their server during schema work. Back up local database and media directories; create a safe backup/branch of Neon before migration. Use the existing Neon **research** project and the same database/branch on both laptops. Never use identifiable patient data or public internet exposure. Keep existing frontend changes. Extract the ZIP into the repository root preserving paths. Do not replace backend/.env: edit only relevant entries; .env.example is a template.

## 2. Configure database on both laptops
In backend/.env, set using the actual connection strings from your team's Neon project (not the placeholders):
```dotenv
DATABASE_URL=postgresql://USER:PASSWORD@YOUR-POOLED-HOST/neondb?sslmode=require
DIRECT_DATABASE_URL=postgresql://USER:PASSWORD@YOUR-DIRECT-HOST/neondb?sslmode=require
STORAGE_BACKEND=database
```
Remove/comment any VIGIL_DB_URL entry targeting SQLite. If it is also in your PowerShell environment, run `Remove-Item Env:VIGIL_DB_URL -ErrorAction SilentlyContinue`. The explicit VIGIL_DB_URL override takes precedence. Preserve all other model/reference settings. Never commit real .env or paste connection strings into chat.

## 3. Apply the migration once, from one laptop
PowerShell in repository root:
```powershell
cd backend
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -c "from app.db.database import engine; print(engine.dialect.name)"
```
Expected: postgresql. If sqlite, stop: the config still points to SQLite.

```powershell
.\.venv\Scripts\python.exe -m alembic current
.\.venv\Scripts\python.exe -m alembic upgrade head
.\.venv\Scripts\python.exe -m alembic current
```
Expected head: 0004_shared_media. The earlier 0003 migration adds reference_version to PostgreSQL. If the database has pre-existing tables but no Alembic revision, or if a migration errors, STOP and inspect the schema; do not drop tables, stamp blindly or run the old SQLite migration to resolve a conflict. A genuinely empty isolated Neon database can be upgraded from base. SQLite automatically creates the new media table and adds the missing reference_version during startup; do not apply Alembic to an existing unversioned SQLite DB.

## 4. Existing images referenced by Neon
A new migration cannot conjure files from other laptops. On the laptop that owns the original files (stop writes during migration), from backend:
```powershell
.\.venv\Scripts\python.exe scripts/migrate_shared_media.py
```
This is read-only. It reports each original and overlay as ready, shared, missing_or_invalid, blocked_original or not_applicable. For a single ID add --case-id 1. Original hashes must match the existing metadata. Legacy heatmaps use their already-associated path and are checked as valid PNGs; old overlays lack an independent historical checksum. If needed, run on the teammate's original laptop with its original configured directories. A foreign absolute path is not guessed. Missing originals/overlays stay visibly unavailable until recovered. Don't invent or attach unrelated heatmaps.

After confirming permitted, de-identified content and reviewing the dry run:
```powershell
.\.venv\Scripts\python.exe scripts/migrate_shared_media.py --apply --confirm-deidentified
.\.venv\Scripts\python.exe scripts/migrate_shared_media.py
```
Apply commits per examination, is repeatable, and retains all source files. Review and inference records remain unchanged. A failed overlay doesn't prevent copying a verified original. On either laptop, shared mode does not silently serve legacy local paths. The script only processes examination rows ALREADY in Neon, not rows that exist solely in SQLite. Keep the local SQLite database and media backup. For a local-only research image, uploading the original into Neon creates a new examination; its historical reviews do not transfer. A full cross-database history merge with ID remapping is deliberately not included; do not use the old metadata-only importer as a blanket merge, especially on a populated shared database.

## 5. Start both clients
From backend:
```powershell
cd ..
.\scripts\run_dev.ps1
```
Open http://127.0.0.1:8000/api/health on each laptop. Expect:
```json
{"status":"ok","database":"ok","database_dialect":"postgresql","storage_backend":"database","shared_images":true}
```
Other fields (model_loaded and device) are also returned. The health flag describes configured storage and connectivity, not proof that every legacy image is migrated. Visit the frontend at http://127.0.0.1:5173.

## 6. Two-laptop acceptance test
Use an isolated Neon test branch/database and a permitted de-identified research image, never an active/shared demonstration database for deletion tests.
1. Both clients report postgresql/database/shared_images=true.
2. Laptop A uploads one new image. Confirm original and genuine overlay (if generated).
3. Laptop B refreshes and opens that case without copying files. Confirm matching image and overlay, case ID, review status. A's local directories should not be needed.
4. Restart B and verify retrieval persists. Change region on a disposable pending case; if a new overlay is generated B sees it; unavailable overlays remain unavailable.
5. Try a duplicate image: same existing examination, not a second case. Try invalid input; verify no phantom case.
6. On the isolated DB only, delete the disposable case; verify it and its media disappear on both clients. Do not use Clear all on a team database.
7. Test offline Neon connection: app must not switch to SQLite or serve unrelated local files.

## Automated verification
From backend, use local Python environment, with isolated fixtures:
```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -p test_media_validation.py -v
.\.venv\Scripts\python.exe -m pytest tests/test_shared_media.py tests/test_api_and_scheduler.py -v
.\.venv\Scripts\python.exe -m pytest tests -v
```
44 pure Python/Pillow tests passed (6 new media validation and 38 existing logic tests). Python compileall, previous clinical frontend production build and archived queue tests passed. SQLAlchemy/pytest/Torch/psycopg/Alembic unavailable in this execution environment, so new database/API tests and live Neon migration/two-laptop tests have not yet run. Test fixtures are artificial and are NOT clinical evaluation results. No credentials or cloud database were accessed.

Next: run isolated database tests, verify a new permitted scan across both clients, then implement PostgreSQL concurrent-review tests. Actual model calibration/evaluation remains dataset-dependent.
