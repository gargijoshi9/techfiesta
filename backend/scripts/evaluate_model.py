"""
Frozen held-out evaluation on the 500-image evaluation split.
Must only be run AFTER calibration_v1.json and OOF thresholds are fixed.
Generates:
- docs/technical/evaluation/evaluation_metrics.json
- docs/technical/evaluation/threshold_comparison.csv
- docs/technical/evaluation/model_comparison.csv
- docs/technical/evaluation/{roc_curve,precision_recall_curve,confusion_matrix,
  calibration_curve,score_distribution,threshold_tradeoff,model_comparison}.png
- docs/technical/evaluation/MODEL_EVALUATION.md
"""
import csv
import json
import sys
from datetime import datetime, timezone
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from sklearn.calibration import calibration_curve
from sklearn.metrics import auc, confusion_matrix, precision_recall_curve, roc_curve

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.core.config import REPO_ROOT, settings
from app.ml.calibration import (
    apply_calibration,
    compute_classification_metrics,
    load_calibration_artifact,
    stable_sigmoid,
)

NAVY = "#102F39"
TEAL = "#2EC3AB"
AMBER = "#D46B27"
SLATE = "#607D8B"


def _style_ax(ax, title: str, xlabel: str, ylabel: str) -> None:
    ax.set_title(title, fontsize=12, fontweight="bold", color=NAVY, pad=10)
    ax.set_xlabel(xlabel, fontsize=10, color="#172B34")
    ax.set_ylabel(ylabel, fontsize=10, color="#172B34")
    ax.grid(True, linestyle="--", alpha=0.35, color="#CBD5E1")
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)


def main() -> None:
    art_dir = settings.VIGIL_DATA_DIR / "artifacts" / "calibration"
    cal_art_path = art_dir / "calibration_v1.json"
    cal_cache_path = art_dir / "cache_calibration.csv"
    eval_cache_path = art_dir / "cache_evaluation.csv"

    if not cal_art_path.exists() or not cal_cache_path.exists():
        raise FileNotFoundError("Run calibrate_model.py first.")
    if not eval_cache_path.exists():
        raise FileNotFoundError("Run run_batch_inference.py --split evaluation first.")

    cal_artifact = load_calibration_artifact(cal_art_path)
    dn_platt_art = cal_artifact["models"]["densenet121-res224-chex"]["artifact"]
    rn_platt_art = cal_artifact["models"]["resnet50-res512-all"]["artifact"]
    oof_thresh = cal_artifact["models"]["densenet121-res224-chex"]["experimental_thresholds_oof"]

    youden_th = float(oof_thresh["youden_j"]["threshold"])
    sens90_th = float(oof_thresh["sens_90"]["threshold"])
    max_f1_th = float(oof_thresh["max_f1"]["threshold"])

    with eval_cache_path.open("r", encoding="utf-8") as f:
        eval_rows = list(csv.DictReader(f))
    ok_rows = [r for r in eval_rows if r["status"] == "available"]
    failed_count = len(eval_rows) - len(ok_rows)

    y = np.array([int(r["pneumothorax_binary"]) for r in ok_rows], dtype=int)
    dn_log = np.array([float(r["dn_pneumo_logit"]) for r in ok_rows], dtype=np.float64)
    dn_sig = np.array([float(r["dn_pneumo_sigmoid"]) for r in ok_rows], dtype=np.float64)
    dn_op = np.array([float(r["dn_pneumo_op_norm"]) for r in ok_rows], dtype=np.float64)
    dn_eff = np.array([float(r["dn_effusion_op_norm"]) for r in ok_rows], dtype=np.float64)
    dn_ed = np.array([float(r["dn_edema_op_norm"]) for r in ok_rows], dtype=np.float64)
    dn_lat = np.array([float(r["dn_latency_ms"]) for r in ok_rows], dtype=np.float64)

    rn_log = np.array([float(r["rn_pneumo_logit"]) for r in ok_rows], dtype=np.float64)
    rn_op = np.array([float(r["rn_pneumo_op_norm"]) for r in ok_rows], dtype=np.float64)
    rn_eff = np.array([float(r["rn_effusion_op_norm"]) for r in ok_rows], dtype=np.float64)
    rn_ed = np.array([float(r["rn_edema_op_norm"]) for r in ok_rows], dtype=np.float64)
    rn_lat = np.array([float(r["rn_latency_ms"]) for r in ok_rows], dtype=np.float64)

    dn_cal = apply_calibration(dn_log, dn_platt_art)
    rn_cal = apply_calibration(rn_log, rn_platt_art)

    # Core configurations on 500 held-out evaluation images
    configs = {
        "densenet_op_norm_0_50": compute_classification_metrics(y, dn_op, 0.50, bootstrap_n=1000),
        "densenet_raw_sigmoid_0_50": compute_classification_metrics(y, dn_sig, 0.50, bootstrap_n=1000),
        "densenet_calibrated_0_50": compute_classification_metrics(y, dn_cal, 0.50, bootstrap_n=1000),
        "densenet_calibrated_youden": compute_classification_metrics(y, dn_cal, youden_th, bootstrap_n=1000),
        "densenet_calibrated_sens90": compute_classification_metrics(y, dn_cal, sens90_th, bootstrap_n=1000),
        "densenet_calibrated_maxf1": compute_classification_metrics(y, dn_cal, max_f1_th, bootstrap_n=1000),
        "resnet50_exploratory_op_norm_0_50": compute_classification_metrics(y, rn_op, 0.50, bootstrap_n=1000),
        "resnet50_exploratory_calibrated_youden": compute_classification_metrics(y, rn_cal, float(cal_artifact["models"]["resnet50-res512-all"]["experimental_thresholds_oof"]["youden_j"]["threshold"]), bootstrap_n=1000),
    }

    for k, lat in (
        ("densenet_op_norm_0_50", dn_lat),
        ("densenet_calibrated_0_50", dn_lat),
        ("densenet_calibrated_youden", dn_lat),
        ("densenet_calibrated_sens90", dn_lat),
        ("resnet50_exploratory_op_norm_0_50", rn_lat),
        ("resnet50_exploratory_calibrated_youden", rn_lat),
    ):
        configs[k]["mean_latency_ms"] = round(float(np.mean(lat)), 2)
        configs[k]["p95_latency_ms"] = round(float(np.percentile(lat, 95)), 2)

    # Cross-model agreement analysis on 500 evaluation images
    def _gate_stats(name: str, flagged_mask: np.ndarray, manual_review_mask: np.ndarray) -> dict:
        eligible = flagged_mask & (~manual_review_mask)
        n = len(y)
        pos_total = int(np.sum(y == 1))
        pos_flagged = int(np.sum(flagged_mask & (y == 1)))
        pos_eligible = int(np.sum(eligible & (y == 1)))
        pos_blocked = pos_flagged - pos_eligible
        neg_promoted = int(np.sum(eligible & (y == 0)))
        return {
            "strategy": name,
            "total": n,
            "manual_review_count": int(np.sum(manual_review_mask)),
            "manual_review_rate": round(float(np.mean(manual_review_mask)), 4),
            "eligible_promotion_count": int(np.sum(eligible)),
            "eligible_promotion_rate": round(float(np.mean(eligible)), 4),
            "positive_blocked_from_promotion": pos_blocked,
            "negative_incorrectly_promoted": neg_promoted,
            "cohort_eligible_sensitivity": round(pos_eligible / pos_total, 4) if pos_total else 0.0,
        }

    # 1. Existing global 3-finding raw gate (op_norm >= 0.50 or spread >= 0.25)
    p_dis = ((dn_op >= 0.50) != (rn_op >= 0.50)) | (np.abs(dn_op - rn_op) >= 0.25)
    eff_dis = ((dn_eff >= 0.50) != (rn_eff >= 0.50)) | (np.abs(dn_eff - rn_eff) >= 0.25)
    ed_dis = ((dn_ed >= 0.50) != (rn_ed >= 0.50)) | (np.abs(dn_ed - rn_ed) >= 0.25)
    global_mr = p_dis | eff_dis | ed_dis

    # 2. Pneumothorax-only raw gate
    pneumo_raw_mr = p_dis

    # 3. Independently calibrated Pneumothorax agreement (both calibrated >= youden_th / rn_youden or |dn_cal - rn_cal| < 0.25)
    rn_youden = float(cal_artifact["models"]["resnet50-res512-all"]["experimental_thresholds_oof"]["youden_j"]["threshold"])
    cal_dis = ((dn_cal >= youden_th) != (rn_cal >= rn_youden)) | (np.abs(dn_cal - rn_cal) >= 0.25)

    agreement_analysis = [
        _gate_stats("1. Global 3-finding raw gate (live)", dn_op >= 0.50, global_mr),
        _gate_stats("2. Pneumothorax-only raw gate", dn_op >= 0.50, pneumo_raw_mr),
        _gate_stats("3. Independently calibrated Pneumothorax gate", dn_cal >= youden_th, cal_dis),
        _gate_stats("4. Primary-model-only (calibrated Youden)", dn_cal >= youden_th, np.zeros_like(y, dtype=bool)),
    ]

    out_dir = REPO_ROOT / "docs" / "technical" / "evaluation"
    out_dir.mkdir(parents=True, exist_ok=True)

    # Save CSVs
    with (out_dir / "threshold_comparison.csv").open("w", newline="", encoding="utf-8") as f:
        keys = ["config", "threshold", "sensitivity", "specificity", "precision", "f1", "accuracy", "balanced_accuracy", "tp", "fp", "tn", "fn"]
        w = csv.DictWriter(f, fieldnames=keys)
        w.writeheader()
        for cname in ("densenet_op_norm_0_50", "densenet_calibrated_0_50", "densenet_calibrated_maxf1", "densenet_calibrated_youden", "densenet_calibrated_sens90"):
            m = configs[cname]
            w.writerow({"config": cname, **{k: m[k] for k in keys if k != "config"}})

    with (out_dir / "model_comparison.csv").open("w", newline="", encoding="utf-8") as f:
        keys = ["config", "auroc", "auprc", "sensitivity", "specificity", "f1", "brier_score", "ece", "mean_latency_ms", "p95_latency_ms"]
        w = csv.DictWriter(f, fieldnames=keys)
        w.writeheader()
        for cname, m in configs.items():
            w.writerow({"config": cname, **{k: m.get(k) for k in keys if k != "config"}})

    # Generate 7 Charts
    # 1. ROC Curve
    fig, ax = plt.subplots(figsize=(6.5, 5))
    for label, scores, col in (
        (f"DenseNet121 (AUROC={configs['densenet_calibrated_0_50']['auroc']:.3f})", dn_cal, NAVY),
        (f"ResNet50 exploratory* (AUROC={configs['resnet50_exploratory_op_norm_0_50']['auroc']:.3f})", rn_cal, TEAL),
    ):
        fpr, tpr, _ = roc_curve(y, scores)
        ax.plot(fpr, tpr, label=label, color=col, linewidth=2.2)
    ax.plot([0, 1], [0, 1], "--", color="#94A3B8", linewidth=1)
    _style_ax(ax, f"ROC Curve — Held-Out Evaluation (n={len(y)}, pos={int(y.sum())})", "False Positive Rate (1 - Specificity)", "True Positive Rate (Sensitivity)")
    ax.legend(loc="lower right", frameon=True)
    fig.tight_layout()
    fig.savefig(out_dir / "roc_curve.png", dpi=160)
    plt.close(fig)

    # 2. Precision-Recall Curve
    fig, ax = plt.subplots(figsize=(6.5, 5))
    for label, scores, col in (
        (f"DenseNet121 (AUPRC={configs['densenet_calibrated_0_50']['auprc']:.3f})", dn_cal, NAVY),
        (f"ResNet50 exploratory* (AUPRC={configs['resnet50_exploratory_op_norm_0_50']['auprc']:.3f})", rn_cal, TEAL),
    ):
        prec_c, rec_c, _ = precision_recall_curve(y, scores)
        ax.plot(rec_c, prec_c, label=label, color=col, linewidth=2.2)
    ax.axhline(float(np.mean(y)), linestyle="--", color="#94A3B8", label=f"Baseline prevalence ({np.mean(y):.3f})")
    _style_ax(ax, f"Precision-Recall Curve (n={len(y)}, pos={int(y.sum())})", "Recall (Sensitivity)", "Precision")
    ax.legend(loc="upper right", frameon=True)
    fig.tight_layout()
    fig.savefig(out_dir / "precision_recall_curve.png", dpi=160)
    plt.close(fig)

    # 3. Confusion Matrix (Original op_norm >= 0.50 vs Calibrated Youden)
    fig, axes = plt.subplots(1, 2, figsize=(9.5, 4.2))
    for ax, (title, preds) in zip(axes, (
        (f"DenseNet Raw op_norm >= 0.50", (dn_op >= 0.50).astype(int)),
        (f"DenseNet Calibrated >= {youden_th:.3f}", (dn_cal >= youden_th).astype(int)),
    )):
        cm = confusion_matrix(y, preds, labels=[0, 1])
        ax.imshow(cm, cmap="Blues")
        for i in range(2):
            for j in range(2):
                ax.text(j, i, str(cm[i, j]), ha="center", va="center", fontsize=13, fontweight="bold", color=NAVY if cm[i, j] < cm.max()*0.6 else "white")
        ax.set_xticks([0, 1], ["Pred Neg", "Pred Pos"])
        ax.set_yticks([0, 1], ["True Neg", "True Pos"])
        ax.set_title(title, fontsize=11, fontweight="bold", color=NAVY)
    fig.suptitle(f"Held-Out Confusion Matrices (n={len(y)})", fontsize=12, fontweight="bold", color=NAVY)
    fig.tight_layout()
    fig.savefig(out_dir / "confusion_matrix.png", dpi=160)
    plt.close(fig)

    # 4. Calibration Curve
    fig, ax = plt.subplots(figsize=(6.5, 5))
    for label, probs, col in (
        (f"Uncalibrated Sigmoid (ECE={configs['densenet_raw_sigmoid_0_50']['ece']:.3f})", dn_sig, AMBER),
        (f"Platt Calibrated (ECE={configs['densenet_calibrated_0_50']['ece']:.3f})", dn_cal, NAVY),
        (f"Raw op_norm (ECE={configs['densenet_op_norm_0_50']['ece']:.3f})", dn_op, TEAL),
    ):
        frac_pos, mean_pred = calibration_curve(y, np.clip(probs, 0, 1), n_bins=8, strategy="quantile")
        ax.plot(mean_pred, frac_pos, "o-", label=label, color=col, linewidth=2)
    ax.plot([0, 1], [0, 1], "--", color="#94A3B8", label="Perfect calibration")
    _style_ax(ax, f"Calibration Reliability Diagram — DenseNet121 (n={len(y)})", "Mean Predicted Probability / Score", "Observed Positive Fraction")
    ax.legend(loc="upper left", frameon=True, fontsize=9)
    fig.tight_layout()
    fig.savefig(out_dir / "calibration_curve.png", dpi=160)
    plt.close(fig)

    # 5. Score Distribution by Ground-Truth Label
    fig, ax = plt.subplots(figsize=(6.5, 5))
    ax.hist(dn_cal[y == 0], bins=20, alpha=0.65, label=f"Pneumothorax− (n={int((y==0).sum())})", color=SLATE, density=True)
    ax.hist(dn_cal[y == 1], bins=20, alpha=0.65, label=f"Pneumothorax+ (n={int((y==1).sum())})", color=TEAL, density=True)
    ax.axvline(youden_th, color=AMBER, linestyle="--", linewidth=2, label=f"Youden threshold ({youden_th:.3f})")
    _style_ax(ax, "Calibrated DenseNet121 Score Distribution", "Calibrated Probability", "Density")
    ax.legend(frameon=True)
    fig.tight_layout()
    fig.savefig(out_dir / "score_distribution.png", dpi=160)
    plt.close(fig)

    # 6. Threshold Performance on Calibration Data ONLY (n=200)
    with cal_cache_path.open("r", encoding="utf-8") as f:
        cal_rows = [r for r in csv.DictReader(f) if r["status"] == "available"]
    cal_y = np.array([int(r["pneumothorax_binary"]) for r in cal_rows], dtype=int)
    cal_dn_cal = apply_calibration(np.array([float(r["dn_pneumo_logit"]) for r in cal_rows]), dn_platt_art)
    ths = np.linspace(0.05, 0.85, 40)
    s_list, sp_list, f1_list = [], [], []
    for t in ths:
        m = compute_classification_metrics(cal_y, cal_dn_cal, float(t))
        s_list.append(m["sensitivity"])
        sp_list.append(m["specificity"])
        f1_list.append(m["f1"])
    fig, ax = plt.subplots(figsize=(6.5, 5))
    ax.plot(ths, s_list, label="Sensitivity", color=TEAL, linewidth=2.2)
    ax.plot(ths, sp_list, label="Specificity", color=NAVY, linewidth=2.2)
    ax.plot(ths, f1_list, label="F1 Score", color=AMBER, linewidth=2.0)
    ax.axvline(youden_th, color="#475569", linestyle="--", label=f"Selected Youden ({youden_th:.3f})")
    _style_ax(ax, f"Threshold Trade-off on Calibration Split Only (n={len(cal_y)})", "Calibrated Score Threshold", "Metric Value")
    ax.legend(frameon=True)
    fig.tight_layout()
    fig.savefig(out_dir / "threshold_tradeoff.png", dpi=160)
    plt.close(fig)

    # 7. Model Performance Comparison Bar Chart
    fig, ax = plt.subplots(figsize=(7.5, 5))
    names = ["DenseNet\nop_norm>=0.5", "DenseNet\nCal>=0.5", "DenseNet\nYouden", "ResNet50*\nExploratory"]
    keys_bar = ["densenet_op_norm_0_50", "densenet_calibrated_0_50", "densenet_calibrated_youden", "resnet50_exploratory_calibrated_youden"]
    x = np.arange(len(names))
    w = 0.25
    ax.bar(x - w, [configs[k]["auroc"] for k in keys_bar], w, label="AUROC", color=NAVY)
    ax.bar(x, [configs[k]["sensitivity"] for k in keys_bar], w, label="Sensitivity", color=TEAL)
    ax.bar(x + w, [configs[k]["specificity"] for k in keys_bar], w, label="Specificity", color=AMBER)
    ax.set_xticks(x, names)
    ax.set_ylim(0, 1.05)
    _style_ax(ax, f"Held-Out Model Comparison (n={len(y)}; *ResNet50 has NIH overlap)", "Configuration", "Score")
    ax.legend(frameon=True)
    fig.tight_layout()
    fig.savefig(out_dir / "model_comparison.png", dpi=160)
    plt.close(fig)

    # Dashboard-compatible evaluation_metrics.json
    primary = configs["densenet_calibrated_youden"]
    baseline = configs["densenet_op_norm_0_50"]
    report = {
        "dataset_name": "NIH ChestX-ray14 (held-out frontal PA/AP evaluation split)",
        "evaluated_at": datetime.now(timezone.utc).isoformat(),
        "model_name": "densenet121-res224-chex",
        "evaluated_configuration": f"Platt-calibrated DenseNet121 (experimental threshold {youden_th:.4f})",
        "active_live_configuration": "Uncalibrated DenseNet121 op_norm (threshold 0.50) + global 3-finding agreement",
        "sample_count": int(len(y)),
        "failed_inference_count": failed_count,
        "exploratory": False,
        "calibrated": True,
        "calibration_method": "platt_scaling",
        "threshold": primary["threshold"],
        "sensitivity": primary["sensitivity"],
        "specificity": primary["specificity"],
        "precision": primary["precision"],
        "f1": primary["f1"],
        "accuracy": primary["accuracy"],
        "balanced_accuracy": primary["balanced_accuracy"],
        "auroc": primary["auroc"],
        "auprc": primary["auprc"],
        "brier_score": primary["brier_score"],
        "ece": primary["ece"],
        "confusion_matrix": {"tp": primary["tp"], "tn": primary["tn"], "fp": primary["fp"], "fn": primary["fn"]},
        "median_latency_ms": round(float(np.median(dn_lat)), 2),
        "p95_latency_ms": round(float(np.percentile(dn_lat, 95)), 2),
        "baseline_op_norm_0_50": baseline,
        "all_configurations": configs,
        "cross_model_agreement": agreement_analysis,
        "limitation_notice": (
            "Evaluated on selectively sampled NIH ChestX-ray14 (18.8% positive prevalence) with NLP report-derived labels. "
            "ResNet50 metrics are exploratory due to NIH ChestX-ray8 training overlap."
        ),
        "charts": [
            "roc_curve.png",
            "precision_recall_curve.png",
            "confusion_matrix.png",
            "calibration_curve.png",
            "score_distribution.png",
            "threshold_tradeoff.png",
            "model_comparison.png",
        ],
    }
    (out_dir / "evaluation_metrics.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(f"Held-out evaluation complete (n={len(y)}, failed={failed_count}).")
    print(f"  Baseline op_norm>=0.50: AUROC={baseline['auroc']}, Sens={baseline['sensitivity']}, Spec={baseline['specificity']}, F1={baseline['f1']}, ECE={baseline['ece']}")
    print(f"  Calibrated 0.50:       AUROC={configs['densenet_calibrated_0_50']['auroc']}, Sens={configs['densenet_calibrated_0_50']['sensitivity']}, Spec={configs['densenet_calibrated_0_50']['specificity']}, ECE={configs['densenet_calibrated_0_50']['ece']}")
    print(f"  Calibrated Youden:     th={primary['threshold']}, Sens={primary['sensitivity']}, Spec={primary['specificity']}, F1={primary['f1']}, TP={primary['tp']}, FN={primary['fn']}")
    print(f"  Agreement analysis: {agreement_analysis}")


if __name__ == "__main__":
    main()
