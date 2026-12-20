"""
Verify TorchXRayVision densenet121-res224-chex inference, Grad-CAM, and TTA
on at least two distinct real chest X-ray images.
"""
import sys
from pathlib import Path
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.config import settings
from app.services.gradcam import generate_gradcam_overlay
from app.services.inference import model_service
from app.services.preprocessing import preprocess_radiograph
from app.services.uncertainty import estimate_uncertainty_tta


def main() -> None:
    model_service.load()
    print(f"Model: {model_service.weights_name}")
    print(f"Version: {model_service.model_version}")
    print(f"Device: {model_service.device} (available: {model_service.available_devices()})")
    print(f"Loaded: {model_service.loaded}")
    if not model_service.loaded:
        print(f"Load error: {model_service.load_error}")
        sys.exit(1)
    print(f"Pathologies ({len(model_service.pathologies)}): {model_service.pathologies}")

    samples_dir = settings.VIGIL_DATA_DIR / "samples"
    imgs = sorted(
        p for p in samples_dir.iterdir()
        if p.is_file() and p.suffix.lower() in {".png", ".jpg", ".jpeg"}
    )
    if len(imgs) < 2:
        print("Need at least 2 sample images in data/samples/. Run download_samples.py first.")
        sys.exit(1)

    outputs = []
    for p in imgs[:3]:
        with Image.open(p) as im:
            gray = im.convert("L")
            prep = preprocess_radiograph(gray)
            inf = model_service.predict(prep)
            overlay, hm_status = generate_gradcam_overlay(model_service, gray, prep, "Pneumothorax")
            tta = estimate_uncertainty_tta(model_service, prep, "Pneumothorax")
        print(f"\n--- {p.name} ({prep.orig_width}x{prep.orig_height}) ---")
        print(f"Status: {inf.status} | Latency: {inf.latency_ms} ms")
        print(f"Pneumothorax score: {inf.pneumothorax_score}")
        print(f"All target scores: {inf.pathology_scores}")
        print(f"Grad-CAM status: {hm_status} (overlay size: {overlay.size if overlay else None})")
        print(f"TTA: mean={tta.tta_mean_score}, std={tta.tta_std_score}, stability={tta.stability_label}")
        outputs.append(inf.pneumothorax_score)

    assert len(set(outputs)) >= 2, "Expected distinct outputs for distinct images!"
    print("\nVERIFICATION PASSED: Distinct real radiographs produced independent inference outputs.")


if __name__ == "__main__":
    main()
