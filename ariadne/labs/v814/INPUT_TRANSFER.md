# Native production input transfer
The original V814 fixture passed, but production requires the exact V812 R2 model and approved triptych. No silent fallback.
1. Run `python ariadne/labs/v814/stage_input.py SOURCE.glb REFERENCE.png ariadne-v814-input.zip`.
2. Use an explicitly authorized Actions artifact, or attach the ZIP to an explicitly authorized release in this repository and enter its tag in the V814 workflow. This repository is public: **release attachments may be public**. Do not publish private or confidential assets. No automatic release creation or sharing is performed by this change.
3. Run mode prepare for native Cycles baseline renders. Mode refine requires matching baseline.png and reviewed marks.json, so never fabricate marks or reuse unrelated cameras.
4. For private production, stage an authorized artifact using a private environment with access control, or run the same native scripts locally. Do not attach a self-hosted runner to an untrusted public repository.
This is an input route, not evidence of production execution or artistic improvement.
