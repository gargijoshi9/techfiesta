# VIGIL Live Demo Guide (TechFiesta 2027 · HC-05)

1. **Start the application**: Run `./scripts/run_dev.sh` and open `http://127.0.0.1:5173`.
2. **Radiologist Worklist (Empty State → Real Inference)**:
   - Show that the SQLite database starts empty (no synthetic patients).
   - Click **Import real samples** (or **Upload X-ray** with any de-identified PNG/JPEG chest radiograph).
   - Observe real TorchXRayVision (`densenet121-res224-chex`) inference, Pneumothorax raw scores, inference latency, and queue ordering.
3. **Bounded Displacement & Bypass Protection**:
   - Click **Review suggested** to process the next suggested case.
   - Show how earlier pending cases increment their `Bypasses` counter (`0/2` -> `1/2` -> `2/2`).
   - Once a waiting case reaches `2/2`, it is marked **Protected** (blue badge) and no routine AI promotion can overtake it again.
   - Demonstrate **Manual Override · Review Now** and **Mark Clinician Emergency Priority** in the right-hand dark inspector, noting that manual overrides do not increment AI bypasses on other cases.
4. **AI Examination Studio**:
   - Click **Open Studio** on any case.
   - Toggle **Original** vs **Grad-CAM Attribution**, adjust **Heatmap opacity**, **Zoom/Pan**, and **Brightness/Contrast**.
   - Point out **TTA Prediction Stability** (`Stable` / `Moderate variability` / `Unstable`) and **Distribution Status** (k-NN cosine distance vs reference set).
5. **Queue Policy Comparison**:
   - Open **Queue Policy** to compare FIFO, unbounded AI flags-first, and VIGIL bounded displacement across the real recorded examinations in SQLite.
6. **Model Reliability Centre**:
   - Open **Model Reliability** to show live device (`MPS`/`CPU`), processed count, average latency, TTA stability distribution, honest `Evaluation pending` status, and the persistent audit trail.
