# Deadline plan | 19–20 December IST
Budget assumes one developer with about six focused hours. Stop feature work at least two hours before the actual portal cutoff. The official PDF comes first.

1. First 30 min. Open index.html, run node test.cjs, verify both tabs and mobile layout. Capture the simulator at cap 2 and worklist after two reviews. Save the original files as a fallback.
2. Next 60 min. Verify a permitted public sample and pretrained model are available. In a fresh Python environment try TorchXRayVision with a pneumothorax-trained checkpoint such as densenet121-res224-chex. Confirm label support, transforms, output meaning and usage terms. If blocked after one hour, keep the synthetic demo and document the blocker.
3. Next 90 min. Build a local FastAPI endpoint per CONTRACT.md. Test valid and invalid files before UI integration. Serve the analysis page from the same origin. Avoid serving the repository root, model files or private data.
4. Next 60 min. Add an independent Analysis tab with original, raw model result, provenance, busy, unavailable and retry states. Never attach the fixture score. Add Grad-CAM only if genuine gradients and coordinate mapping work.
5. Next 45 min. Rehearse no-network fallback, keyboard use, small screens and override. Add feature-distance monitoring later if no fitted reference exists.
6. Last 75 min. Export the two best visuals to the six-slide official template. Label simulations and proposed capabilities. Delete slide seven, export PDF and reopen it. Verify the portal deadline.

If two people are available, split model/API and interface/presentation. Agree on CONTRACT.md before parallel editing. Next sprint after submission: patient-level benchmark, calibration, shift detection and clinician-priority tests.
