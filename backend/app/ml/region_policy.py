"""Anatomical routing policy; never infer chest from an unspecified image."""
from typing import Literal, get_args

BodyPart = Literal["unknown", "chest", "hand", "wrist", "elbow", "shoulder", "forearm",
                   "humerus", "finger", "knee", "ankle", "foot", "hip", "leg", "spine"]
BODY_PARTS = get_args(BodyPart)
REGIONS = tuple(p for p in BODY_PARTS if p not in ("unknown", "chest"))
CONFIRMED = ("operator", "sample_manifest")


def chest_route(part, source):
    return part == "chest" and source in CONFIRMED


def checkpoint_classes(meta, task, region):
    if not isinstance(meta, dict) or any(meta.get(k) != v for k, v in {
        "architecture": "resnet18", "preprocessing": "letterbox-rgb-imagenet-v1",
        "task": task, "region": region, "format_version": 1, "trained": True,
    }.items()):
        raise ValueError("Checkpoint metadata does not match the requested task/region.")
    if not all(isinstance(meta.get(k), str) and meta[k].strip() for k in ("dataset", "license")):
        raise ValueError("Dataset and license metadata are required.")
    classes = meta.get("classes")
    if task == "abnormality":
        if classes != ["normal", "abnormal"]:
            raise ValueError("Expected normal/abnormal class order.")
    elif task == "anatomy":
        if not isinstance(classes, list) or len(classes) < 2 or any(c not in BODY_PARTS[1:] for c in classes) or len(set(classes)) != len(classes):
            raise ValueError("Invalid anatomy classes.")
    else:
        raise ValueError("Unsupported task.")
    return classes
