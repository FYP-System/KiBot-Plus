
"""Install and verify the KiBot+ MiniFASNetV2 CPU model."""

import argparse
import hashlib
import platform
import struct
import subprocess
import sys
import tempfile
from pathlib import Path
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parent
REPO = ROOT / "vendor" / "Silent-Face-Anti-Spoofing"

COMMIT = "b6d5f04ad78778917853b25c778acef6d5626d15"
BASE_URL = (
    "https://raw.githubusercontent.com/"
    "minivision-ai/Silent-Face-Anti-Spoofing/"
    + COMMIT + "/"
)

CPU_INDEX = "https://download.pytorch.org/whl/cpu"

# Expected Git blob hashes from the pinned upstream version.
FILES = {
    "src/model_lib/MiniFASNet.py":
        "548f77346020bcbdb5d2bcff362a10d0bb338104",
    "src/data_io/transform.py":
        "5aa1654bfb98fc0d906fad5aeefa1b3357569277",
    "src/data_io/functional.py":
        "a448bc2cd5c44ee0b9efcc044c04ffd86206999b",
    "resources/anti_spoof_models/2.7_80x80_MiniFASNetV2.pth":
        "47c4af2023fb072c0f5b0e0ade4824053a0558e1",
    "LICENSE":
        "233b067e02f4fc5c1797e7db791dac53579323bd",
}


def run(*args):
    subprocess.check_call(list(args))


def pip(*args):
    run(sys.executable, "-m", "pip", *args)


def verify_blob(data, expected):
    header = f"blob {len(data)}\0".encode()
    actual = hashlib.sha1(header + data).hexdigest()
    if actual != expected:
        raise RuntimeError("Downloaded file integrity check failed.")


def verify_files():
    for relative, expected in FILES.items():
        path = REPO / relative
        if not path.is_file():
            raise RuntimeError(f"Missing model file: {relative}")
        verify_blob(path.read_bytes(), expected)


def download_model():
    REPO.parent.mkdir(parents=True, exist_ok=True)

    if REPO.exists():
        raise RuntimeError(
            "Existing vendor files are incomplete or different. "
            "Back up and rename that folder before retrying."
        )

    with tempfile.TemporaryDirectory(dir=REPO.parent) as tmp:
        stage = Path(tmp) / "model"
        stage.mkdir()

        for relative, expected in FILES.items():
            print(f"Downloading {relative}...")
            request = Request(
                BASE_URL + relative,
                headers={"User-Agent": "KiBot-Plus-Setup"}
            )

            with urlopen(request, timeout=120) as response:
                data = response.read(10_000_001)

            if len(data) > 10_000_000:
                raise RuntimeError("Unexpected download size.")

            verify_blob(data, expected)

            target = stage / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data)

        stage.rename(REPO)

    print("Official model files downloaded and verified.")


def install_dependencies():
    try:
        run(sys.executable, "-c", "import torch")
    except subprocess.CalledProcessError:
        print("Installing CPU PyTorch...")
        try:
            pip("install", "--index-url", CPU_INDEX, "torch>=2.3")
        except subprocess.CalledProcessError:
            if (
                platform.system() == "Linux"
                and platform.machine().lower() in ("aarch64", "arm64")
            ):
                pip("install", "torch>=2.3")
            else:
                raise

    try:
        run(sys.executable, "-c", "from PIL import Image")
    except subprocess.CalledProcessError:
        pip("install", "Pillow")


def check():
    verify_files()

    import numpy as np
    from ai.liveness_detector import PassiveLiveness

    live = PassiveLiveness()

    if not live.load():
        raise RuntimeError(live.error)

    _, detail = live.check(
        np.zeros((240, 320, 3), dtype=np.uint8),
        (100, 60, 80, 80),
        None
    )

    if "Unavailable" in detail or "%" not in detail:
        raise RuntimeError(detail)

    print("MiniFASNetV2 loaded successfully.")
    print("CPU inference smoke test completed.")
    print("Real-camera anti-spoofing accuracy requires testing.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()

    print(
        f"KiBot+ liveness | {platform.system()} "
        f"{platform.machine()} | Python {platform.python_version()}"
    )

    if struct.calcsize("P") != 8:
        raise RuntimeError("64-bit Python and operating system required.")

    if args.check:
        check()
        return

    if not REPO.exists():
        download_model()

    verify_files()
    install_dependencies()

    run(sys.executable, str(Path(__file__).resolve()), "--check")

    print("KiBot+ liveness setup completed.")


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(f"Liveness setup failed: {exc}", file=sys.stderr)
        sys.exit(1)
