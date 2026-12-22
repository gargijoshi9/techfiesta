# Phase 4 — Multiple anatomical regions (research prototype)

## Installation
Stop both servers, back up the repository and SQLite database, then copy the ZIP's
backend/ and frontend/ directories into the existing techfiesta root, replacing
only files listed as modified in INSTALL_PHASE4.txt. New files are whole files.
No dependency additions, model downloads, dataset downloads or DB deletion needed.
From PowerShell at project root:

    cd backend
    .\.venv\Scripts\python.exe -m pytest -v
    cd ..\frontend
    npm run build
    cd ..
    .\scripts\run_dev.ps1

Expected suite: 52 tests (38 dependency-free, 14 API/migration).
Full runtime tests must be performed locally; this environment lacks Torch and SQLAlchemy.

## Verify routing
1. Select Chest (frontal) in Worklist before uploading a known frontal chest radiograph.
   Existing chest ML, queue settings and Grad-CAM remain available.
2. Select Wrist and upload a different wrist radiograph. With no regional weight,
   the app must report unavailable, never show a pneumothorax score, and require
   manual review. Repeat for knee, elbow and shoulder.
3. Leave region Unassigned for mixed batches. Open Studio, confirm the region
   manually, enter a reason, click Confirm & re-analyze. Case ID, original upload
   time, review history, bypasses, clinician priority and acknowledgement remain.
   Duplicate bytes return the existing case; correct via Studio instead.
4. Try Suggest anatomy. With no trained anatomy checkpoint, expect unavailable.
   Trained suggestions never automatically change the region.
5. Model Reliability shows checkpoint readiness for each region. Only confirmed
   chest cases enter chest metrics/AI promotion. Regional scores remain advisory.
6. Existing database rows are preserved. Their previous chest classification is
   marked legacy_unconfirmed because past uploads had no anatomy field. Historic
   predictions are retained in the DB but withheld from the UI and AI routing.
   Pending records can be confirmed/reanalyzed; reviewed records cannot be altered.

## Optional training (required to obtain regional model scores)

A separate ResNet18 checkpoint for each region predicts binary abnormality
(normal vs abnormal), not specific fractures, diagnoses, severity or localization.
A separate optional ResNet18 suggests anatomy classes learned from its own manifest.
Only use de-identified, licensed data and clinically appropriate image-level labels.
For MURA (https://stanfordmlgroup.github.io/competitions/mura/), use the site terms.
MURA is an upper-extremity study-level normal/abnormal dataset, not a general
fracture dataset or a knee dataset. Do not treat study-level labels as verified
image-level labels without an explicit justified labeling protocol. Pediatric
wrist data such as https://doi.org/10.1038/s41597-022-01328-z has limited population
scope. Obtain separate appropriately labeled datasets for knee, ankle, foot, hip,
leg, spine, etc.; confirm terms before training or sharing data or weights.

Prepare a UTF-8 CSV:
    patient_id,image_path,split,body_part,label
    PATIENT_A,images/a.png,train,wrist,0
    PATIENT_B,images/b.png,train,wrist,1
    PATIENT_C,images/c.png,validation,wrist,0
    PATIENT_D,images/d.png,validation,wrist,1
    PATIENT_E,images/e.png,test,wrist,0
    PATIENT_F,images/f.png,test,wrist,1

Above is a schema example, NOT a sufficient dataset. Use substantial patient-level
splits (train/validation/test), never share patients across splits, and avoid
near-duplicates, site leakage, confounders and inappropriate image views. The
script rejects exact duplicate image bytes and overlapping patient identifiers,
but cannot independently confirm identity, label quality or near-duplicates.
Use only PNG/JPEG 8-bit images consistent with the app's image preprocessing.
For anatomy training, include varied known body parts in all three splits;
label column is ignored (body_part supplies the target). Unknown anatomy is
not a trainable class in this implementation.

From backend directory (replace example paths and dataset/license strings with
the real dataset and actual license/terms):

    .\.venv\Scripts\python.exe scripts\train_regional.py --task abnormality --region wrist --manifest C:\datasets\wrist\manifest.csv --root C:\datasets\wrist --dataset "Dataset name" --license "Actual license" --epochs 10
    .\.venv\Scripts\python.exe scripts\train_regional.py --task anatomy --manifest C:\datasets\anatomy\manifest.csv --root C:\datasets\anatomy --dataset "Dataset name" --license "Actual license" --epochs 10

Use --from-scratch if no ImageNet download is desired; it is not equivalent to
training with pretrained features. Default initial weights are ImageNet, and
the saved checkpoint is produced only after supervised medical dataset training.
GPU used for training if available; inference always CPU. Outputs land at
data/weights/regional/wrist.pt and anatomy.pt with neighboring JSON reports.
Repeat with each region's own data and --region knee, elbow, shoulder, etc.
The server loads on demand, strictly checks metadata, class order and weights,
and never downloads a missing checkpoint. If replacing a checkpoint, use
--overwrite explicitly. Then reanalyze a pending case.
Validation macro F1 chooses the best epoch; held-out accuracy, macro F1, and
binary AUROC are reported once. These metrics are not clinical validation.
Model readiness "verified and used" means format/load and inference succeeded,
not that model provenance or performance has been independently verified.

## Limitations
No regional or anatomy checkpoint is supplied. Non-chest inference has not been
trained or independently evaluated. Regional heatmaps, calibration, uncertainty,
distribution shift and cross-model agreement are not implemented. DICOM, view
classification, automatic clinical severity, clinical validation and production
security/authorization remain outside this prototype. Selecting anatomy does not
prove the image is from that region; human confirmation remains required.
