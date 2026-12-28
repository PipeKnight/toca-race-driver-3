"""Reproduce the game SDK from a local checkout of PipeKnight/ps2nr."""
import hashlib
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import zipfile

GAME = "toca-race-driver-3"
REV = "66b45270e204a3ab83f134ead6c286b1915c12f9"
SHA256 = "2e78264b25d8d5cda68b81daf56e98df26909d033e69388277a717caef6237d4"
ROOT = Path(__file__).resolve().parents[1]
NAME = f"ps2-native-recomp-{REV}"


def obtain(path):
    path = Path(path).resolve()
    if path.is_file() and hashlib.sha256(path.read_bytes()).hexdigest() == SHA256:
        return path
    bundle = ROOT / "ps2nr-sdk.zip"
    if bundle.is_file():
        if hashlib.sha256(bundle.read_bytes()).hexdigest() != SHA256:
            raise RuntimeError("Bundled ps2nr SDK verification failed")
        return bundle
    src = Path(os.environ.get("PIPEKNIGHT_PS2_SOURCE", ROOT.parent / "ps2nr")).resolve()
    if not (src / ".git").exists():
        raise RuntimeError("Clone PipeKnight/ps2nr beside the game or set PIPEKNIGHT_PS2_SOURCE")
    # Execute the pinned exporter even when the working tree is ahead.
    code = subprocess.check_output(["git", "-C", src, "show", REV + ":scripts/export_backend.py"])
    subprocess.run([sys.executable, "-I", "-c",
                    "__file__='scripts/export_backend.py';exec(compile(" + repr(code) +
                    ",__file__,'exec'))", GAME, REV, path, "--sha256", SHA256], cwd=src, check=True)
    if hashlib.sha256(path.read_bytes()).hexdigest() != SHA256:
        raise RuntimeError("ps2nr archive verification failed")
    return path


def prepare(folder):
    folder = Path(folder)
    destination = folder / NAME
    marker = destination / "PIPEKNIGHT"
    if destination.exists():
        if marker.read_text().splitlines() != [GAME, REV]:
            raise RuntimeError(f"Unexpected backend in {destination}")
        return destination
    folder.mkdir(parents=True, exist_ok=True)
    archive = obtain(folder / (NAME + ".zip"))
    with tempfile.TemporaryDirectory(dir=folder) as temp, zipfile.ZipFile(archive) as z:
        z.extractall(temp)
        source = Path(temp) / NAME
        for script in source.rglob("*.sh"):
            script.chmod(0o755)
        source.rename(destination)
    return destination


if __name__ == "__main__":
    print(obtain(sys.argv[1] if len(sys.argv) > 1 else ROOT / "local/setup" / (NAME + ".zip")))
