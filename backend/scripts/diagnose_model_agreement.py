"""
Read-only diagnostic script comparing densenet121-res224-chex and
resnet50-res512-all across local sample radiographs without modifying
any database records or stored predictions.
"""
import csv
import sys
import time
from pathlib import Path
import numpy as np
import torch
import torchxrayvision as xrv
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.core.config import REPO_ROOT, settings
from app.ml.model_agreement import FINDINGS, build_model_evidence
from app.ml.preprocessing import preprocess_radiograph

SHARED_PAIRS = (
    ("Pneumothorax", "Pneumothorax"),
    ("Pleural Effusion", "Effusion"),
    ("Edema", "Edema"),
)


def _select_device() -> str:
    if torch.cuda.is_available():
        return "cuda"
    if getattr(torch.backends, "mps", None) and torch.backends.mps.is_available():
        return "mps"
    return "cpu"


def _raw_and_final_densenet(model, tensor: torch.Tensor):
    with torch.inference_mode():
        feats = model.features(tensor)
        out = torch.nn.functional.relu(feats, inplace=False)
        out = torch.nn.functional.adaptive_avg_pool2d(out, (1, 1)).view(feats.size(0), -1)
        logits = model.classifier(out)
        probs = torch.sigmoid(logits)
        final = model(tensor)
    return logits[0].cpu().numpy(), probs[0].cpu().numpy(), final[0].cpu().numpy()


def _raw_and_final_resnet(model, tensor: torch.Tensor):
    with torch.inference_mode():
        logits = model.model(tensor)
        probs = torch.sigmoid(logits)
        final = model(tensor)
    return logits[0].cpu().numpy(), probs[0].cpu().numpy(), final[0].cpu().numpy()


def main() -> None:
    device = _select_device()
    samples_dir = settings.VIGIL_DATA_DIR / "samples"
    images = sorted(
        p for p in samples_dir.iterdir()
        if p.is_file() and p.suffix.lower() in {".png", ".jpg", ".jpeg"}
    )
    if not images:
        print("No sample images found in data/samples/")
        return

    dn = xrv.models.DenseNet(weights="densenet121-res224-chex").to(device).eval()
    rn = xrv.models.ResNet(weights="resnet50-res512-all").to(device).eval()

    csv_path = REPO_ROOT / "docs" / "technical" / "model_agreement_diagnostics.csv"
    rows = []

    global_agree = 0
    pneumo_only_agree = 0

    for img_path in images:
        with Image.open(img_path) as im:
            gray = im.convert("L")
            raw_arr = np.asarray(gray, dtype=np.float32)
            in_w, in_h = gray.size
            in_min, in_max = float(raw_arr.min()), float(raw_arr.max())

            prep224 = preprocess_radiograph(gray, 224)
            prep512 = preprocess_radiograph(gray, 512)

        t0 = time.perf_counter()
        dn_logits, dn_probs, dn_final = _raw_and_final_densenet(dn, prep224.tensor.to(device))
        dn_ms = round((time.perf_counter() - t0) * 1000.0, 2)

        t1 = time.perf_counter()
        rn_logits, rn_probs, rn_final = _raw_and_final_resnet(rn, prep512.tensor.to(device))
        rn_ms = round((time.perf_counter() - t1) * 1000.0, 2)

        dn_scores = {}
        rn_scores = {}
        row = {
            "filename": img_path.name,
            "input_size": f"{in_w}x{in_h}",
            "input_range": f"[{in_min:.0f},{in_max:.0f}]",
            "dn_tensor_shape": str(tuple(prep224.tensor.shape)),
            "dn_tensor_range": f"[{float(prep224.tensor.min()):.1f},{float(prep224.tensor.max()):.1f}]",
            "rn_tensor_shape": str(tuple(prep512.tensor.shape)),
            "rn_tensor_range": f"[{float(prep512.tensor.min()):.1f},{float(prep512.tensor.max()):.1f}]",
            "dn_latency_ms": dn_ms,
            "rn_latency_ms": rn_ms,
        }

        for display_name, raw_name in SHARED_PAIRS:
            dn_idx = dn.pathologies.index(raw_name)
            rn_idx = rn.pathologies.index(raw_name)
            dn_scores[display_name] = float(dn_final[dn_idx])
            rn_scores[display_name] = float(rn_final[rn_idx])

            key = display_name.lower().replace(" ", "_")
            row[f"dn_{key}_logit"] = round(float(dn_logits[dn_idx]), 4)
            row[f"dn_{key}_sigmoid"] = round(float(dn_probs[dn_idx]), 4)
            row[f"dn_{key}_final"] = round(float(dn_final[dn_idx]), 4)
            row[f"rn_{key}_logit"] = round(float(rn_logits[rn_idx]), 4)
            row[f"rn_{key}_sigmoid"] = round(float(rn_probs[rn_idx]), 4)
            row[f"rn_{key}_final"] = round(float(rn_final[rn_idx]), 4)
            row[f"diff_{key}"] = round(abs(float(dn_final[dn_idx]) - float(rn_final[rn_idx])), 4)

        ev = build_model_evidence(
            {"name": "densenet121-res224-chex", "status": "available", "scores": dn_scores},
            [{"name": "resnet50-res512-all", "status": "available", "scores": rn_scores}],
        )
        row["global_review_reasons"] = "; ".join(ev["review_reasons"])
        row["pneumothorax_agreement"] = ev["findings"]["Pneumothorax"]["status"]

        if not ev["review_reasons"]:
            global_agree += 1
        if ev["findings"]["Pneumothorax"]["status"] == "agreement":
            pneumo_only_agree += 1

        rows.append(row)
        print(
            f"{img_path.name[:34]:34s} | "
            f"DN Pneumo: logit={row['dn_pneumothorax_logit']:6.3f} sig={row['dn_pneumothorax_sigmoid']:.4f} final={row['dn_pneumothorax_final']:.4f} | "
            f"RN Pneumo: logit={row['rn_pneumothorax_logit']:6.3f} sig={row['rn_pneumothorax_sigmoid']:.4f} final={row['rn_pneumothorax_final']:.4f} | "
            f"PneumoGate={row['pneumothorax_agreement']}"
        )

    with csv_path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)

    print(f"\nSaved diagnostic CSV to {csv_path}")
    print(f"Global agreement (all 3 findings): {global_agree}/{len(rows)}")
    print(f"Pneumothorax-only agreement: {pneumo_only_agree}/{len(rows)}")


if __name__ == "__main__":
    main()
