# VIGIL | Product requirements
HC-05 · TechFiesta 2027 · Idea prototype · 20 December 2026

## Product decision
A radiologist should be able to see which frontal chest radiograph the system suggests reviewing next, why it moved, and which other examinations had to wait. The research question is how much of the speed benefit of AI flagging can be retained while limiting repeated overtaking of missed positives.

The prototype serves a hackathon evaluator playing a radiologist. All examples are synthetic or public, de-identified, permitted research samples. No diagnosis, patient-facing advice, exclusion from review or clinical deployment.

## One complete journey
1. Open Worklist. Inspect CX-002, a low-score fixture. Review the next two suggested cases. Watch CX-002 reach its two-bypass limit.
2. Inspect the decision reason. Choose any remaining case manually. The log records that choice without counting it as an AI bypass.
3. Open Queue simulator. Replay the same 12 arrivals across three policies. Change the limit and see both the missed case and mean positive wait change.
4. Next milestone, open an isolated image-analysis panel. Process one supported public frontal X-ray, show source, finding score, image-quality warnings, latency and optional attribution. Require manual review on errors. Never apply synthetic results to this image.

## Scope and acceptance
| Requirement | Delivered starter | Next acceptance test |
|---|---|---|
| Case dashboard | Arrival order, live suggestion, inspector and override | Decision log includes IDs of displaced cases and reason |
| Triage | Binary fixture flags, hard bypass cap | Emergency precedence and protected manual-review handling tested |
| Preprocessing | Local preview only | Reject corrupt images, enforce format and size bounds, reproduce model transforms |
| Detection | Synthetic values only | One supported checkpoint produces reproducible pneumothorax scores for two distinct approved inputs |
| Confidence | No calibrated probabilities | Report raw score first. Fit calibration on separate data before using probability language |
| Explanation | Queue reason | Generate model-derived overlay aligned with original view, allow hiding it |
| Shift awareness | Pending | Compare features against documented reference data, show unavailable until fitted |
| Evaluation | Fixed deterministic replay | Repeat paired workloads on held-out data, report uncertainty and workload |

## Constraints
Keep the demo usable offline. Separate synthetic replay, stored model outputs and live inference visibly. Never infer urgency solely from a finding score. An unflagged scan remains pending. Authoritative clinical urgency always takes precedence in any proposed integration. Bypass limits restrict routine AI promotions only. They cannot guarantee a time to review.

## Evidence plan
Use patient-disjoint development, calibration and test sets. Check pretraining overlap, especially NIH-derived SIIM samples. Report sensitivity, specificity, AUROC, F1, calibration error, attribution peak inside expert mask and median/p95 latency with hardware and sample counts. Compare FIFO, flags first and protected flags on identical arrival and service traces. Track false-negative waits, positive mean, p95, manual-review volume and cap violations. Target zero routine cap violations. Publish trade-offs even if FIFO wins. No measured clinical outcomes yet.

## Deferred
DICOM ingestion, multi-finding severity, segmentation training, PACS, accounts, cloud deployment and live hospital data. No dependency on these for the pitch.
