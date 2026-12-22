"""Train a real three-label EfficientNet checkpoint from permitted chest radiographs.

CSV: patient_id,image_path,split,pneumothorax,effusion,edema
Split values: train, validation, test; binary labels only; patient-disjoint.
"""
import argparse
import csv
import hashlib
import json
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.ml.model_agreement import FINDINGS

LABEL_COLUMNS = ("pneumothorax", "effusion", "edema")


def load_rows(csv_path: Path, root: Path):
    groups = {s: [] for s in ("train", "validation", "test")}
    patient_splits, hashes = {}, set()
    root = root.resolve()
    with csv_path.open(encoding="utf-8-sig", newline="") as file:
        reader = csv.DictReader(file)
        if not set(("patient_id", "image_path", "split", *LABEL_COLUMNS)).issubset(reader.fieldnames or []):
            raise ValueError("Missing required CSV columns")
        for row in reader:
            patient, split = row["patient_id"].strip(), row["split"].strip()
            if not patient or split not in groups:
                raise ValueError("Patient ID and train/validation/test split required")
            if patient_splits.setdefault(patient, split) != split:
                raise ValueError("Patient leakage across splits")
            path = (root / row["image_path"]).resolve()
            if not path.is_relative_to(root) or not path.is_file() or path.suffix.lower() not in (".png", ".jpg", ".jpeg"):
                raise ValueError("Image path must point to PNG/JPEG within image root")
            digest = hashlib.sha256(path.read_bytes()).hexdigest()
            if digest in hashes:
                raise ValueError("Duplicate image content")
            hashes.add(digest)
            values = [row[key].strip() for key in LABEL_COLUMNS]
            if any(value not in ("0", "1") for value in values):
                raise ValueError("All three labels must be explicit 0/1; unknown is not negative")
            groups[split].append((path, [int(value) for value in values]))
    for split, rows in groups.items():
        if not rows or any({labels[i] for _, labels in rows} != {0, 1} for i in range(3)):
            raise ValueError(f"{split} must have both positive and negative cases for all three findings")
    return groups


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--csv", type=Path, required=True)
    parser.add_argument("--image-root", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--dataset", required=True, help="Permitted dataset and source citation")
    parser.add_argument("--epochs", type=int, default=10)
    parser.add_argument("--batch-size", type=int, default=16)
    parser.add_argument("--lr", type=float, default=1e-4)
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()
    if args.epochs < 1 or args.batch_size < 1 or args.lr <= 0:
        parser.error("Positive epochs, batch size and learning rate required")
    groups = load_rows(args.csv, args.image_root)
    import numpy as np
    import torch
    from PIL import Image, ImageOps
    from torch.utils.data import Dataset, DataLoader
    from sklearn.metrics import roc_auc_score, f1_score
    from app.ml.secondary_models import create_efficientnet, efficientnet_transform, EFFICIENTNET_ID

    random.seed(args.seed)
    np.random.seed(args.seed)
    torch.manual_seed(args.seed)
    if torch.cuda.is_available():
        torch.cuda.manual_seed_all(args.seed)
    device = "cuda" if torch.cuda.is_available() else ("mps" if torch.backends.mps.is_available() else "cpu")
    transform = efficientnet_transform()

    class LabelledXrays(Dataset):
        def __init__(self, rows):
            self.rows = rows
        def __len__(self):
            return len(self.rows)
        def __getitem__(self, index):
            path, labels = self.rows[index]
            with Image.open(path) as img:
                image = transform(ImageOps.exif_transpose(img))
            return image, torch.tensor(labels, dtype=torch.float32)

    loaders = {name: DataLoader(LabelledXrays(rows), batch_size=args.batch_size,
                               shuffle=(name == "train"), num_workers=0)
               for name, rows in groups.items()}
    model = create_efficientnet(pretrained=True).to(device)
    labels = np.array([label for _, label in groups["train"]])
    ratio = (len(labels) - labels.sum(axis=0)) / labels.sum(axis=0)
    loss_fn = torch.nn.BCEWithLogitsLoss(pos_weight=torch.tensor(ratio, dtype=torch.float32, device=device))
    optimizer = torch.optim.AdamW(model.parameters(), lr=args.lr)

    def evaluate(split):
        model.eval()
        truths, scores = [], []
        with torch.inference_mode():
            for images, labels in loaders[split]:
                logits = model(images.to(device))
                scores.extend(torch.sigmoid(logits).cpu().numpy())
                truths.extend(labels.numpy())
        truth, score = np.asarray(truths), np.asarray(scores)
        if not np.isfinite(score).all():
            raise RuntimeError("Nonfinite model scores")
        return {finding: {"auroc": float(roc_auc_score(truth[:, i], score[:, i])),
                          "f1_at_0_5": float(f1_score(truth[:, i], score[:, i] >= .5, zero_division=0))}
                for i, finding in enumerate(FINDINGS)}

    best = -1.0
    args.output.parent.mkdir(parents=True, exist_ok=True)
    # A failed run must not replace an existing valid model checkpoint.
    best_state = None
    for epoch in range(args.epochs):
        model.train()
        losses = []
        for images, labels in loaders["train"]:
            optimizer.zero_grad(set_to_none=True)
            loss = loss_fn(model(images.to(device)), labels.to(device))
            if not torch.isfinite(loss):
                raise RuntimeError("Nonfinite training loss")
            loss.backward()
            optimizer.step()
            losses.append(loss.item())
        metrics = evaluate("validation")
        macro = sum(v["auroc"] for v in metrics.values()) / len(FINDINGS)
        print(f"Epoch {epoch+1}: loss={np.mean(losses):.4f}, validation macro AUROC={macro:.4f}")
        if macro > best:
            best = macro
            best_state = {k: v.detach().cpu().clone() for k, v in model.state_dict().items()}
    model.load_state_dict(best_state)
    test = evaluate("test")  # test is used once, after selecting validation checkpoint
    payload = {"architecture": EFFICIENTNET_ID, "findings": list(FINDINGS), "trained": True,
               "state_dict": best_state, "dataset": args.dataset, "seed": args.seed,
               "validation_macro_auroc": best, "test_metrics": test,
               "sample_counts": {k: len(v) for k, v in groups.items()}, "calibrated": False}
    tmp = args.output.with_suffix(args.output.suffix + ".tmp")
    torch.save(payload, tmp)
    tmp.replace(args.output)
    print(json.dumps({"test_metrics": test, "sample_counts": payload["sample_counts"], "calibrated": False}, indent=2))
    print("Saved trained checkpoint:", args.output)


if __name__ == "__main__":
    main()
