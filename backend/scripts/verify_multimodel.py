"""Run genuine model comparison on two or more local, permitted frontal chest X-rays."""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.core.config import settings
from app.ml.inference import model_service
from app.ml.preprocessing import preprocess_radiograph
from app.utils.image_validation import validate_and_decode_image


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--images", type=Path, nargs="+", help="Local permitted PNG/JPEG radiographs")
    parser.add_argument("--require-efficientnet", action="store_true")
    args = parser.parse_args()
    paths = args.images or sorted(p for p in (settings.VIGIL_DATA_DIR / "samples").glob("*")
                                  if p.suffix.lower() in {".png", ".jpg", ".jpeg"})[:3]
    if len(paths) < 2:
        parser.error("Provide at least two distinct de-identified frontal chest radiographs")
    model_service.load()
    if not model_service.loaded:
        sys.exit("Primary model unavailable")
    if not model_service.secondary_models or any(m.model is None for m in model_service.secondary_models):
        sys.exit("Secondary model unavailable; inspect /api/model/status and install the configured weights")
    if args.require_efficientnet and not any(m.name.startswith("efficientnet") for m in model_service.secondary_models):
        sys.exit("EfficientNet checkpoint not configured")
    seen = set()
    for path in paths:
        image = validate_and_decode_image(path.read_bytes())
        if image.image_hash in seen:
            sys.exit("Duplicate sample image")
        seen.add(image.image_hash)
        output = model_service.predict(preprocess_radiograph(image.pil_image))
        evidence = model_service.compare(image.pil_image, output)
        if output.status != "available" or any(m["status"] != "available" for m in evidence["models"]):
            sys.exit("Model inference unavailable; do not interpret missing scores as negative")
        print(json.dumps({"sample": len(seen), "models": evidence["models"],
                          "findings": evidence["findings"]}, indent=2, allow_nan=False))
    print("Inference smoke check passed; not a labelled accuracy or clinical validation test.")


if __name__ == "__main__":
    main()
