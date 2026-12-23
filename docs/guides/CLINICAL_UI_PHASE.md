# Clinical UI refinement (dataset-independent)

Baseline: gargijoshi9/techfiesta, commit 110a645f4c36369c645f4206118ef5fec7629dbe.
No backend, model weights, scheduling rules, database schema, API endpoints or dependencies changed.

## What changed
- Worklist: clinician-oriented summary, emergency notices, review suggestions, attention filter, examination details, upload and review actions.
- Examinations: original image and optional real model overlay, image controls, plain-language finding descriptions, priority controls, anatomy selection, and collapsible model details.
- Review order: recorded-case comparisons separated from synthetic simulation; identical orders are reported honestly. Comparison cap is not a change to the live queue policy.
- AI reliability: explains available evaluation metrics and reports missing evidence without inventing values.
- Shared styling: consistent clinical colors, typography, responsive cards, keyboard focus and status labels.

## Verify locally (Windows PowerShell)
From the repository root, stop any running dev servers first:
```powershell
cd frontend
npm install
npm run build
cd ..
.\scripts\run_dev.ps1
```
Wait for backend startup to finish, then open http://127.0.0.1:5173.

Optional fixture-only rendering test (from frontend):
```powershell
npx esbuild tests/clinical_ui_render.test.tsx --bundle --platform=node --format=cjs --jsx=automatic --outfile=.clinical-ui-test.cjs
node .clinical-ui-test.cjs
Remove-Item .clinical-ui-test.cjs
```
The fixture data is not evaluation evidence.

## Manual verification
Use existing authorized research/demo images and an isolated test database for destructive operations.
1. Worklist: search/filter, select an examination, upload, review, and inspect history. Check priority/emergency and acknowledge controls on a test case.
2. Examinations: switch images, zoom/pan/reset, adjust display controls; check original and overlay (only when available), finding explanations and technical details. Select a non-chest study and confirm that unsupported predictions are not fabricated.
3. Review order: compare recorded cases, highlight a row, change the comparison cap, then switch to synthetic simulation. Confirm identical results are accurately described when applicable.
4. AI reliability: verify values match the backend and unavailable evaluation/calibration shows an explicit unavailable state.
5. Resize to tablet/mobile, use Tab navigation, and check for overflow, clipping, and legibility.

## Evidence and limitations
Production TypeScript/Vite build passed. Fixture rendering/wording checks passed. Archived offline queue checks passed. Browser visual and live API interactions were not verified here because the browser executable was unavailable. Backend tests were not rerun because this environment lacked the backend Python stack; no backend code was modified.
This remains a research prototype. Uncalibrated scores are not clinical probabilities; overlays do not prove a diagnosis. Clinical review is required.
