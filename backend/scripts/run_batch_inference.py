"""
Run cached batch inference for densenet121-res224-chex and resnet50-res512-all
on a specified labelled split (calibration | evaluation | demonstration)
without touching Neon PostgreSQL or generating Grad-CAMs.
"""
import argparse
import csv
import sys
import time
from pathlib import Path
import torch
import torchxrayvision as xrv
from PIL import Image, ImageOps

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.core.config import REPO_ROOT, settings
from app.ml.distribution_shift import check_distribution_shift
from app.ml.preprocessing import preprocess_radiograph


def _select_device() -> str:
    if torch.cuda.is_available():
        return "cuda"
    if getattr(torch.backends, "mps", None) and torch.backends.mps.is_available():
        return "mps"
    return "cpu"


def _forward_densenet(model, batch_tensor: torch.Tensor):
    with torch.inference_mode():
        feats = model.features(batch_tensor)
        out = torch.nn.functional.relu(feats, inplace=False)
        pooled = torch.nn.functional.adaptive_avg_pool2d(out, (1, 1)).view(feats.size(0), -1)
        logits = model.classifier(pooled)
        sig = torch.sigmoid(logits)
        final = model(batch_tensor)
    return logits.cpu().numpy(), sig.cpu().numpy(), final.cpu().numpy(), pooled.cpu()


def _forward_resnet(model, batch_tensor: torch.Tensor):
    with torch.inference_mode():
        logits = model.model(batch_tensor)
        sig = torch.sigmoid(logits)
        final = model(batch_tensor)
    return logits.cpu().numpy(), sig.cpu().numpy(), final.cpu().numpy()


def run_batch(split: str, batch_size: int = 16, force: bool = False) -> Path:
    out_dir = settings.VIGIL_DATA_DIR / "artifacts" / "calibration"
    out_dir.mkdir(parents=True, exist_ok=True)
    cache_path = out_dir / f"cache_{split}.csv"
    if cache_path.exists() and not force:
        print(f"Using cached inference at {cache_path}")
        return cache_path

    labels_path = settings.VIGIL_DATA_DIR / "labelled" / split / "labels.csv"
    if not labels_path.exists():
        raise FileNotFoundError(f"Missing {labels_path}")

    with labels_path.open("r", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))

    device = _select_device()
    print(f"Running batch inference on split='{split}' ({len(rows)} images) using device='{device}'...")

    dn = xrv.models.DenseNet(weights="densenet121-res224-chex").to(device).eval()
    rn = xrv.models.ResNet(weights="resnet50-res512-all").to(device).eval()

    dn_p_idx = dn.pathologies.index("Pneumothorax")
    dn_eff_idx = dn.pathologies.index("Effusion")
    dn_ed_idx = dn.pathologies.index("Edema")

    rn_p_idx = rn.pathologies.index("Pneumothorax")
    rn_eff_idx = rn.pathologies.index("Effusion")
    rn_ed_idx = rn.pathologies.index("Edema")

    results = []
    for start in range(0, len(rows), batch_size):
        chunk = rows[start : start + batch_size]
        t224, t512, valid_meta = [], [], []
        for r in chunk:
            img_path = REPO_ROOT / r["local_path"]
            try:
                with Image.open(img_path) as im:
                    gray = ImageOps.exif_transpose(im).convert("L")
                    p224 = preprocess_radiograph(gray, 224).tensor
                    p512 = preprocess_radiograph(gray, 512).tensor
                t224.append(p224)
                t512.append(p512)
                valid_meta.append((r, "available"))
            except Exception as exc:
                results.append({
                    "image_id": r["image_id"],
                    "patient_id": r["patient_id"],
                    "pneumothorax_binary": r["pneumothorax_binary"],
                    "original_label": r["original_label"],
                    "status": f"error:{type(exc).__name__}",
                })

        if not valid_meta:
            continue

        b224 = torch.cat(t224, dim=0).to(device)
        b512 = torch.cat(t512, dim=0).to(device)

        t0 = time.perf_counter()
        dn_log, dn_sig, dn_fin, dn_emb = _forward_densenet(dn, b224)
        dn_ms = ((time.perf_counter() - t0) * 1000.0) / len(valid_meta)

        t1 = time.perf_counter()
        rn_log, rn_sig, rn_fin = _forward_resnet(rn, b512)
        rn_ms = ((time.perf_counter() - t1) * 1000.0) / len(valid_meta)

        for i, (r, st) in enumerate(valid_meta):
            shift = check_distribution_shift(dn_emb[i])
            results.append({
                "image_id": r["image_id"],
                "patient_id": r["patient_id"],
                "pneumothorax_binary": int(r["pneumothorax_binary"]),
                "original_label": r["original_label"],
                "status": st,
                "shift_status": shift.status,
                "shift_distance": shift.distance,
                "dn_latency_ms": round(dn_ms, 2),
                "dn_pneumo_logit": round(float(dn_log[i, dn_p_idx]), 6),
                "dn_pneumo_sigmoid": round(float(dn_sig[i, dn_p_idx]), 6),
                "dn_pneumo_op_norm": round(float(dn_fin[i, dn_p_idx]), 6),
                "dn_effusion_op_norm": round(float(dn_fin[i, dn_eff_idx]), 6),
                "dn_edema_op_norm": round(float(dn_fin[i, dn_ed_idx]), 6),
                "rn_latency_ms": round(rn_ms, 2),
                "rn_pneumo_logit": round(float(rn_log[i, rn_p_idx]), 6),
                "rn_pneumo_sigmoid": round(float(rn_sig[i, rn_p_idx]), 6),
                "rn_pneumo_op_norm": round(float(rn_fin[i, rn_p_idx]), 6),
                "rn_effusion_op_norm": round(float(rn_fin[i, rn_eff_idx]), 6),
                "rn_edema_op_norm": round(float(rn_fin[i, rn_ed_idx]), 6),
            })

    fieldnames = list(results[0].keys())
    with cache_path.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fieldnames)
        w.writeheader()
        w.writerows(results)
    print(f"Saved {len(results)} cached inference rows to {cache_path}")
    return cache_path


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--split", choices=("calibration", "evaluation", "demonstration"), required=True)
    parser.add_argument("--batch-size", type=int, default=16)
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args()
    run_batch(args.split, batch_size=args.batch_size, force=args.force)
