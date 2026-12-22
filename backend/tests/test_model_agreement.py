"""Regression tests of deterministic reliability logic; no invented clinical metrics."""
import csv
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.ml.model_agreement import FINDINGS, build_model_evidence
from scripts.train_efficientnet import load_rows


def model(name, score, status="available"):
    return {"name": name, "status": status, "scores": dict.fromkeys(FINDINGS, score)}


class AgreementTests(unittest.TestCase):
    def test_agreement(self):
        evidence = build_model_evidence(model("a", .65), [model("b", .7)])
        self.assertEqual(evidence["review_reasons"], [])
        self.assertEqual(evidence["findings"]["Pneumothorax"]["status"], "agreement")
        self.assertEqual(evidence["findings"]["Pneumothorax"]["spread"], .05)

    def test_threshold_crossing(self):
        evidence = build_model_evidence(model("a", .49), [model("b", .51)])
        self.assertEqual(len(evidence["review_reasons"]), 3)
        self.assertEqual(evidence["findings"]["Edema"]["status"], "disagreement")

    def test_large_spread(self):
        self.assertEqual(build_model_evidence(model("a", .55), [model("b", .9)])["findings"]["Edema"]["status"], "disagreement")

    def test_missing_models(self):
        for secondary in ([], [model("b", .9, "unavailable")], [model("b", float("nan"))]):
            evidence = build_model_evidence(model("a", .65), secondary)
            self.assertEqual(evidence["findings"]["Pneumothorax"]["status"], "insufficient_models")
            self.assertTrue(evidence["review_reasons"])

    def test_third_model_failure(self):
        evidence = build_model_evidence(model("a", .65), [model("b", .7), model("c", 0, "error")])
        self.assertEqual(evidence["findings"]["Pneumothorax"]["status"], "insufficient_models")

    def test_dataset_patient_leakage(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            rows = []
            for split in ("train", "validation", "test"):
                for label in (0, 1):
                    name = f"{split}-{label}.png"
                    (root / name).write_bytes(name.encode())  # checksum fixture, not an actual image
                    rows.append([f"{split}-{label}", name, split, label, label, label])
            csv_path = root / "labels.csv"
            def write():
                with csv_path.open("w", newline="") as f:
                    writer = csv.writer(f)
                    writer.writerow(["patient_id", "image_path", "split", "pneumothorax", "effusion", "edema"])
                    writer.writerows(rows)
            write()
            self.assertEqual(len(load_rows(csv_path, root)["test"]), 2)
            rows[-1][0] = rows[0][0]
            write()
            with self.assertRaisesRegex(ValueError, "Patient leakage"):
                load_rows(csv_path, root)


if __name__ == "__main__":
    unittest.main()
