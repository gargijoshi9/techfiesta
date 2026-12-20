"""
Evaluate the loaded model on a separate labelled evaluation set if available
in data/evaluation/manifest.json. Never reports metrics on unlabelled data.
"""
import json
import sys
from pathlib import Path
import numpy as np
from PIL import Image
from sklearn.metrics import confusion_matrix, f1_score, roc_auc_score

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.config import settings
from app.services.inference import model_service
from app.services.preprocessing import preprocess_radiograph


def main() -> None:
    eval_dir = settings.VIGIL_DATA_DIR / "evaluation"
    manifest_path = eval_dir / "manifest.json"
    report_path = eval_dir / "evaluation_report.json"

    if not manifest_path.exists():
        print("No separate labelled evaluation manifest found at data/evaluation/manifest.json. Evaluation pending.")
        return

    data = json.loads(manifest_path.read_text(encoding="utf-8"))
    items = [x for x in data.get("samples", []) if x.get("ground_truth_label") in (0, 1, "Pneumothorax", "No Pneumothorax")]
    if not items:
        print("No labelled items in evaluation manifest. Evaluation pending.")
        return

    model_service.load()
    if not model_service.loaded:
        print(f"Model unavailable: {model_service.load_error}")
        return

    y_true, y_score, latencies = [], [], []
    for item in items:
        p = Path(item["local_path"])
        if not p.is_absolute():
            p = settings.VIGIL_DATA_DIR.parent / p
        with Image.open(p) as im:
            prep = preprocess_radiograph(im.convert("L"))
        inf = model_service.predict(prep)
        if inf.status == "available" and inf.pneumothorax_score is not None:
            gt = 1 if item["ground_truth_label"] in (1, "Pneumothorax") else 0
            y_true.append(gt)
            y_score.append(inf.pneumothorax_score)
            if inf.latency_ms is not None:
                latencies.append(inf.latency_ms)

    y_pred = [1 if s >= settings.VIGIL_FLAG_THRESHOLD else 0 for s in y_score]
    tn, fp, fn, tp = confusion_matrix(y_true, y_pred, labels=[0, 1]).ravel()
    sens = round(float(tp / max(1, tp + fn)), 4)
    spec = round(float(tn / max(1, tn + fp)), 4)
    f1 = round(float(f1_score(y_true, y_pred, zero_division=0)), 4)
    auroc = round(float(roc_auc_score(y_true, y_score)), 4) if len(set(y_true)) == 2 else None

    report = {
        "sample_count": len(y_true),
        "exploratory": len(y_true) < 50,
        "threshold": settings.VIGIL_FLAG_THRESHOLD,
        "sensitivity": sens,
        "specificity": spec,
        "f1": f1,
        "auroc": auroc,
        "confusion_matrix": {"tn": int(tn), "fp": int(fp), "fn": int(fn), "tp": int(tp)},
        "median_latency_ms": round(float(np.median(latencies)), 2) if latencies else None,
    }
    report_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
