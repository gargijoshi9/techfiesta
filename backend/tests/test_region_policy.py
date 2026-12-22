import csv
import sys
import tempfile
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.ml.region_policy import BODY_PARTS, chest_route, checkpoint_classes
from app.ml.regional_dataset import load_rows


class RegionPolicyTests(unittest.TestCase):
    def test_only_confirmed_chest_routes(self):
        for part in BODY_PARTS:
            for source in ("operator", "sample_manifest", "unassigned", "legacy_unconfirmed"):
                self.assertEqual(chest_route(part, source), part == "chest" and source in ("operator", "sample_manifest"))

    def metadata(self):
        return dict(architecture="resnet18", preprocessing="letterbox-rgb-imagenet-v1",
                    task="abnormality", region="wrist", format_version=1, trained=True,
                    dataset="test", license="test", classes=["normal", "abnormal"])

    def test_checkpoint_class_order(self):
        meta = self.metadata()
        self.assertEqual(checkpoint_classes(meta, "abnormality", "wrist"), ["normal", "abnormal"])
        with self.assertRaises(ValueError):
            checkpoint_classes({**meta, "classes": ["abnormal", "normal"]}, "abnormality", "wrist")

    def test_wrong_region_rejected(self):
        with self.assertRaises(ValueError):
            checkpoint_classes(self.metadata(), "abnormality", "knee")

    def test_untrained_or_missing_provenance_rejected(self):
        for meta in ({**self.metadata(), "trained": False}, {**self.metadata(), "license": ""}):
            with self.assertRaises(ValueError):
                checkpoint_classes(meta, "abnormality", "wrist")

    def test_anatomy_rejects_unknown(self):
        meta = {**self.metadata(), "task": "anatomy", "region": "anatomy", "classes": ["chest", "wrist"]}
        self.assertEqual(checkpoint_classes(meta, "anatomy", "anatomy"), ["chest", "wrist"])
        with self.assertRaises(ValueError):
            checkpoint_classes({**meta, "classes": ["chest", "unknown"]}, "anatomy", "anatomy")

    def fixture(self, root):
        rows = []
        for split in ("train", "validation", "test"):
            for label in ("0", "1"):
                key = f"{split}-{label}"
                path = root / (key + ".png")
                path.write_bytes(key.encode())  # manifest tests only, not images
                rows.append([key, path.name, split, "wrist", label])
        return rows

    def write(self, root, rows):
        path = root / "manifest.csv"
        with path.open("w", newline="") as f:
            w = csv.writer(f)
            w.writerow(["patient_id", "image_path", "split", "body_part", "label"])
            w.writerows(rows)
        return path

    def test_valid_manifest(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            groups, classes = load_rows(self.write(root, self.fixture(root)), root, "abnormality", "wrist")
            self.assertEqual(classes, ["normal", "abnormal"])
            self.assertEqual([len(v) for v in groups.values()], [2,2,2])

    def test_patient_leakage(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d); rows = self.fixture(root)
            rows[2][0] = rows[0][0]
            with self.assertRaisesRegex(ValueError, "Patient leakage"):
                load_rows(self.write(root, rows), root, "abnormality", "wrist")

    def test_duplicate_image(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d); rows = self.fixture(root)
            rows[2][1] = rows[0][1]
            with self.assertRaisesRegex(ValueError, "Duplicate"):
                load_rows(self.write(root, rows), root, "abnormality", "wrist")

    def test_class_missing(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d); rows = self.fixture(root)
            with self.assertRaisesRegex(ValueError, "Every split"):
                load_rows(self.write(root, rows[:-1]), root, "abnormality", "wrist")
