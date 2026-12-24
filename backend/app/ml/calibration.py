"""
Post-hoc probability calibration and classification metric utilities.
All calibration artifacts are fitted strictly on the calibration split
and never overwrite pretrained weights or auto-activate in the live queue.
"""
import json
from pathlib import Path
from typing import Any
import numpy as np
from scipy.optimize import minimize, minimize_scalar
from sklearn.metrics import (
    average_precision_score,
    brier_score_loss,
    confusion_matrix,
    log_loss,
    roc_auc_score,
)


def stable_sigmoid(x: np.ndarray) -> np.ndarray:
    x = np.clip(np.asarray(x, dtype=np.float64), -50.0, 50.0)
    return 1.0 / (1.0 + np.exp(-x))


def fit_temperature_scaling(logits: np.ndarray, y: np.ndarray) -> dict[str, Any]:
    logits = np.asarray(logits, dtype=np.float64)
    y = np.asarray(y, dtype=np.float64)

    def nll(temp: float) -> float:
        p = np.clip(stable_sigmoid(logits / temp), 1e-7, 1.0 - 1e-7)
        return float(-np.mean(y * np.log(p) + (1.0 - y) * np.log(1.0 - p)))

    res = minimize_scalar(nll, bounds=(0.05, 10.0), method="bounded")
    return {"method": "temperature_scaling", "temperature": float(res.x)}


def fit_platt_scaling(logits: np.ndarray, y: np.ndarray) -> dict[str, Any]:
    logits = np.asarray(logits, dtype=np.float64)
    y = np.asarray(y, dtype=np.float64)

    def nll(params: np.ndarray) -> float:
        a, b = params
        p = np.clip(stable_sigmoid(a * logits + b), 1e-7, 1.0 - 1e-7)
        reg = 1e-4 * (a * a + b * b)
        return float(-np.mean(y * np.log(p) + (1.0 - y) * np.log(1.0 - p)) + reg)

    res = minimize(nll, x0=np.array([1.0, 0.0]), method="BFGS")
    return {"method": "platt_scaling", "coef": float(res.x[0]), "intercept": float(res.x[1])}


def apply_calibration(logits: np.ndarray, artifact: dict[str, Any]) -> np.ndarray:
    logits = np.asarray(logits, dtype=np.float64)
    method = artifact.get("method")
    if method == "uncalibrated_sigmoid":
        return stable_sigmoid(logits)
    if method == "temperature_scaling":
        return stable_sigmoid(logits / float(artifact["temperature"]))
    if method == "platt_scaling":
        return stable_sigmoid(float(artifact["coef"]) * logits + float(artifact["intercept"]))
    raise ValueError(f"Unsupported calibration method: {method}")


def expected_calibration_error(y_true: np.ndarray, y_prob: np.ndarray, n_bins: int = 10) -> float:
    y_true = np.asarray(y_true, dtype=np.float64)
    y_prob = np.clip(np.asarray(y_prob, dtype=np.float64), 0.0, 1.0)
    bins = np.linspace(0.0, 1.0, n_bins + 1)
    ece = 0.0
    n = len(y_true)
    if n == 0:
        return 0.0
    for i in range(n_bins):
        lo, hi = bins[i], bins[i + 1]
        mask = (y_prob >= lo) & (y_prob <= hi if i == n_bins - 1 else y_prob < hi)
        if np.any(mask):
            acc = float(np.mean(y_true[mask]))
            conf = float(np.mean(y_prob[mask]))
            ece += (float(np.sum(mask)) / n) * abs(acc - conf)
    return round(ece, 4)


def compute_classification_metrics(
    y_true: np.ndarray,
    y_score: np.ndarray,
    threshold: float,
    bootstrap_n: int = 0,
    seed: int = 2027,
) -> dict[str, Any]:
    y_true = np.asarray(y_true, dtype=int)
    y_score = np.asarray(y_score, dtype=np.float64)
    if len(y_true) == 0:
        raise ValueError("Cannot compute metrics on empty array.")
    if not np.all(np.isfinite(y_score)):
        raise ValueError("Non-finite model scores detected.")

    y_pred = (y_score >= threshold).astype(int)
    tn, fp, fn, tp = confusion_matrix(y_true, y_pred, labels=[0, 1]).ravel()

    sens = float(tp / (tp + fn)) if (tp + fn) > 0 else 0.0
    spec = float(tn / (tn + fp)) if (tn + fp) > 0 else 0.0
    prec = float(tp / (tp + fp)) if (tp + fp) > 0 else 0.0
    acc = float((tp + tn) / len(y_true))
    bal_acc = 0.5 * (sens + spec)
    f1 = (2 * prec * sens / (prec + sens)) if (prec + sens) > 0 else 0.0

    has_both = len(set(y_true.tolist())) == 2
    auroc = float(roc_auc_score(y_true, y_score)) if has_both else None
    auprc = float(average_precision_score(y_true, y_score)) if has_both else None

    clipped = np.clip(y_score, 1e-7, 1.0 - 1e-7)
    brier = float(brier_score_loss(y_true, np.clip(y_score, 0.0, 1.0)))
    nll = float(log_loss(y_true, clipped, labels=[0, 1]))
    ece = expected_calibration_error(y_true, y_score)

    out: dict[str, Any] = {
        "sample_count": int(len(y_true)),
        "positive_count": int(np.sum(y_true == 1)),
        "negative_count": int(np.sum(y_true == 0)),
        "threshold": round(float(threshold), 4),
        "tp": int(tp),
        "tn": int(tn),
        "fp": int(fp),
        "fn": int(fn),
        "sensitivity": round(sens, 4),
        "specificity": round(spec, 4),
        "precision": round(prec, 4),
        "f1": round(f1, 4),
        "accuracy": round(acc, 4),
        "balanced_accuracy": round(bal_acc, 4),
        "auroc": round(auroc, 4) if auroc is not None else None,
        "auprc": round(auprc, 4) if auprc is not None else None,
        "brier_score": round(brier, 4),
        "ece": ece,
        "nll": round(nll, 4),
    }

    if bootstrap_n > 0 and has_both:
        rng = np.random.default_rng(seed)
        boots: dict[str, list[float]] = {"auroc": [], "auprc": [], "sensitivity": [], "specificity": [], "f1": []}
        n = len(y_true)
        for _ in range(bootstrap_n):
            idx = rng.integers(0, n, size=n)
            yt = y_true[idx]
            ys = y_score[idx]
            if len(set(yt.tolist())) < 2:
                continue
            yp = (ys >= threshold).astype(int)
            b_tn, b_fp, b_fn, b_tp = confusion_matrix(yt, yp, labels=[0, 1]).ravel()
            b_sens = b_tp / (b_tp + b_fn) if (b_tp + b_fn) > 0 else 0.0
            b_spec = b_tn / (b_tn + b_fp) if (b_tn + b_fp) > 0 else 0.0
            b_prec = b_tp / (b_tp + b_fp) if (b_tp + b_fp) > 0 else 0.0
            b_f1 = (2 * b_prec * b_sens / (b_prec + b_sens)) if (b_prec + b_sens) > 0 else 0.0
            boots["auroc"].append(float(roc_auc_score(yt, ys)))
            boots["auprc"].append(float(average_precision_score(yt, ys)))
            boots["sensitivity"].append(float(b_sens))
            boots["specificity"].append(float(b_spec))
            boots["f1"].append(float(b_f1))
        out["ci_95"] = {
            k: [round(float(np.percentile(v, 2.5)), 4), round(float(np.percentile(v, 97.5)), 4)]
            for k, v in boots.items() if v
        }
    return out


def load_calibration_artifact(path: Path) -> dict[str, Any] | None:
    if not path.exists():
        return None
    data = json.loads(path.read_text(encoding="utf-8"))
    if "models" not in data:
        raise ValueError("Invalid calibration artifact schema.")
    return data
