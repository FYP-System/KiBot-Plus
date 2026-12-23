# Cloud deployment note

The cloud Dockerfile runs `setup_liveness.py` automatically when building the server image. Browser users do not need to run these commands. The instructions below describe local model setup for developers; the Raspberry Pi version remains on `main`. Browser-submitted frames do not prove physical camera provenance. Real-camera and replay tests are required before actual attendance use.

# KiBot+ passive liveness: Raspberry Pi and Windows

The liveness algorithm is unchanged: MiniFASNetV2 passive inference using PyTorch CPU, model file `2.7_80x80_MiniFASNetV2.pth` from Silent-Face-Anti-Spoofing, BGR face crops and upstream preprocessing. The initial threshold is 85%, with three consecutive qualifying observations spaced under one second apart for the same registered identity. The displayed percentage is the raw live-class model score, not a calibrated probability. No GPIO or Raspberry Pi hardware is required for inference.

## Why liveness may not work on another computer
The FER-2013 facial expression model is bundled with KiBot+, while the MiniFASNetV2 liveness model and PyTorch must be installed separately on each computer. The liveness setup script automatically downloads and verifies the required MiniFASNetV2 model files from the official Silent-Face-Anti-Spoofing repository. An internet connection is required during initial installation, but a separate Git installation is not necessary. A 64-bit operating system with Python 3.11 or 3.12 is recommended.

Raspberry Pi (from the project folder):
```bash
source .venv/bin/activate
python setup_liveness.py
python app.py
```

Windows PowerShell (from the project folder, after installing requirements into .venv):
```powershell
.\.venv\Scripts\python.exe setup_liveness.py
.\.venv\Scripts\python.exe app.py
```

To check the setup without downloading anything, run the same Python interpreter with `setup_liveness.py --check`. The script preserves a working installation and reports a missing model, package or inference error. If a partial vendor directory prevents setup, back it up and rename that incomplete directory, then rerun the script. If the CPU PyTorch wheel cannot be installed, use a supported 64-bit Python/OS combination. On Windows, ensure that PyTorch's required runtime libraries are installed if a DLL error occurs.

Source: https://github.com/minivision-ai/Silent-Face-Anti-Spoofing (check upstream license before redistributing). Setup downloads the source and weights directly from the official upstream repository; it does not change the model architecture or threshold. The install-time dummy inference confirms model execution, not biometric accuracy.

## Interpreting the screen
- Unavailable: model files/dependencies or inference failed; check the terminal and run setup.
- Move closer: detected face is too small.
- Identity required: liveness score can be shown but a registered face must be recognized before attendance is recorded.
- Below threshold / Verifying: model is working but not enough qualifying observations. Use even lighting, a clear unobstructed face and an adequate frame rate.
- Verified: the original liveness check passed; enrollment and eligibility still apply.

If liveness is unavailable, camera streaming and expression/identity detection can still work, but new attendance must not be marked without liveness verification. Real-camera testing on your actual Pi and laptop is still required. Back up `data/`, `student_faces/`, `models/` and `vendor/` when updating. Do not copy the Pi virtual environment to Windows or vice versa.
