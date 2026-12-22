"""Train a region-specific research classifier; never generates placeholder weights."""
import argparse
import copy
import json
import random
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import torch
from PIL import Image
from sklearn.metrics import accuracy_score, f1_score, roc_auc_score
from torch.utils.data import Dataset, DataLoader
from app.ml.regional_dataset import load_rows
from app.ml.region_policy import REGIONS
from app.ml.regional_models import build_model, preprocess, checkpoint_path


class Images(Dataset):
    def __init__(self, rows, classes):
        self.rows, self.classes = rows, classes

    def __len__(self):
        return len(self.rows)

    def __getitem__(self, index):
        path, label = self.rows[index]
        with Image.open(path) as image:
            return preprocess(image), self.classes.index(label)


def evaluate(model, loader, device, classes):
    ys, scores = [], []
    model.eval()
    with torch.inference_mode():
        for x, y in loader:
            scores.extend(torch.softmax(model(x.to(device)), dim=1).cpu().tolist())
            ys.extend(y.tolist())
    predictions = [max(range(len(s)), key=s.__getitem__) for s in scores]
    result = {"accuracy": float(accuracy_score(ys, predictions)),
              "macro_f1": float(f1_score(ys, predictions, average="macro", zero_division=0)),
              "images": len(ys)}
    if len(classes) == 2:
        result["auroc"] = float(roc_auc_score(ys, [s[1] for s in scores]))
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--task", choices=["anatomy", "abnormality"], required=True)
    parser.add_argument("--region", choices=REGIONS)
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--dataset", required=True)
    parser.add_argument("--license", required=True)
    parser.add_argument("--epochs", type=int, default=10)
    parser.add_argument("--batch-size", type=int, default=16)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--from-scratch", action="store_true", help="Skip ImageNet initialization/download")
    parser.add_argument("--overwrite", action="store_true")
    args = parser.parse_args()
    if args.task == "abnormality" and not args.region:
        parser.error("--region is required for abnormality")
    if args.task == "anatomy" and args.region:
        parser.error("Do not select a region for anatomy training")
    if args.epochs < 1 or args.batch_size < 1 or not args.dataset.strip() or not args.license.strip():
        parser.error("Positive epochs/batch-size and dataset/license required")
    region = args.region or "anatomy"
    output = checkpoint_path(region)
    if output.exists() and not args.overwrite:
        parser.error(f"{output} exists; explicitly use --overwrite to replace")
    groups, classes = load_rows(args.manifest, args.root, args.task, region)
    random.seed(args.seed)
    torch.manual_seed(args.seed)
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    loaders = {name: DataLoader(Images(rows, classes), batch_size=args.batch_size,
                                shuffle=name == "train", num_workers=0) for name, rows in groups.items()}
    model = build_model(len(classes), pretrained=not args.from_scratch).to(device)
    optimizer = torch.optim.AdamW(model.parameters(), lr=1e-4)
    loss_fn = torch.nn.CrossEntropyLoss()
    best_score, best_state, best_validation = -1, None, None
    for epoch in range(args.epochs):
        model.train()
        for x, y in loaders["train"]:
            optimizer.zero_grad()
            loss = loss_fn(model(x.to(device)), y.to(device))
            if not torch.isfinite(loss):
                raise RuntimeError("Non-finite training loss")
            loss.backward()
            optimizer.step()
        val = evaluate(model, loaders["validation"], device, classes)
        print(f"Epoch {epoch + 1}: {val}", flush=True)
        if val["macro_f1"] > best_score:
            best_score, best_validation = val["macro_f1"], val
            best_state = {k: v.detach().cpu().clone() for k, v in model.state_dict().items()}
    model.load_state_dict(best_state)
    test = evaluate(model, loaders["test"], device, classes)
    metadata = {"architecture": "resnet18", "preprocessing": "letterbox-rgb-imagenet-v1",
                "task": args.task, "region": region, "format_version": 1, "trained": True,
                "classes": classes, "dataset": args.dataset, "license": args.license,
                "model_version": datetime.now(timezone.utc).strftime("regional-%Y%m%dT%H%M%SZ"),
                "validation": best_validation, "test": test, "seed": args.seed,
                "initialization": "random" if args.from_scratch else "ImageNet"}
    output.parent.mkdir(parents=True, exist_ok=True)
    temporary = output.with_suffix(".tmp")
    torch.save({"metadata": metadata, "state_dict": best_state}, temporary)
    temporary.replace(output)
    output.with_suffix(".json").write_text(json.dumps(metadata, indent=2), encoding="utf-8")
    print(f"Saved {output}\nHeld-out test metrics: {test}\nResearch only; not clinically validated.")


if __name__ == "__main__":
    main()
