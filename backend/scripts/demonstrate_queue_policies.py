"""
Phase 4: Isolated queue validation on real NIH ChestX-ray14 cohorts
(40 demonstration images and 500 held-out evaluation images) using the
centralized dataset replay and eligibility evaluator.
Never modifies Neon PostgreSQL.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.services.dataset_replay import compare_real_dataset_replay


def main() -> None:
    for split in ("demonstration", "evaluation"):
        print(f"\n==================== SPLIT: {split.upper()} ====================")
        for mode in ("live_global", "research_calibrated_pneumo"):
            res = compare_real_dataset_replay(split=split, cap=2, mode=mode)
            print(
                f"\nMode={mode} | total={res['total_cases']} | pos={res['positive_count']} | "
                f"eligible={res['eligible_count']} (pos_promoted={res['positive_promoted_count']}, "
                f"neg_promoted={res['negative_promoted_count']}) | "
                f"protection_stops={res['protection_blocked_displacements']}"
            )
            for p in res["policies"]:
                print(
                    f"  {p['policy_name']:24s}: max_bypasses={p['max_bypasses']:2d}, "
                    f"protected={p['protected_count']:3d}, max_disp={p['max_displacement']:3d}, "
                    f"flagged_mean_rank={p['flagged_mean_rank']}, pos_mean_rank={p['positive_mean_rank']}"
                )


if __name__ == "__main__":
    main()
