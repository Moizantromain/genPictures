"""Test de démarrage ComfyUI épinglé, sans modèle, sous le profil expérimental."""

import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

from backend.app.security.macos_sandbox import run_diagnostic


def startup_valid(result: subprocess.CompletedProcess, version: str) -> bool:
    """Exige le GPU MPS, la bonne version et l'absence d'échec d'import intégré."""
    combined = re.sub(r"\x1b\[[0-9;]*m", "", result.stdout + result.stderr)
    failures = ("IMPORT FAILED", "Cannot import", "Traceback (most recent call last)")
    return (result.returncode == 0 and "Device: mps" in combined
            and f"ComfyUI version: {version}" in combined
            and not any(marker in combined for marker in failures))


def main() -> int:
    """Vérifie la révision, puis exécute le test CI avant l'écoute HTTP de ComfyUI."""
    project = Path(__file__).resolve().parents[1]
    pin = json.loads((project / "inference/comfyui.lock.json").read_text())
    source = project / "vendor/ComfyUI"
    python = project / ".venv-comfy/bin/python"
    revision = subprocess.run(["git", "-C", str(source), "rev-parse", "HEAD"],
                              capture_output=True, text=True, check=True, timeout=10).stdout.strip()
    if revision != pin["revision"]:
        raise ValueError("La révision ComfyUI diffère du verrou.")
    subprocess.run(["git", "-C", str(source), "diff", "--quiet", "HEAD", "--"], check=True, timeout=10)
    base = subprocess.run([str(python), "-B", "-c", "import sys; print(sys.base_prefix)"],
                          capture_output=True, text=True, check=True, timeout=10).stdout.strip()
    with tempfile.TemporaryDirectory(prefix="studio-comfy-startup-") as temporary:
        output = Path(temporary).resolve()
        user = output / "user"
        user.mkdir()
        command = [str(python), "-B", str(source / "main.py"),
                   "--quick-test-for-ci", "--offline", "--disable-all-custom-nodes",
                   "--disable-assets", "--disable-auto-launch", "--listen", "127.0.0.1",
                   "--base-directory", str(output), "--user-directory", str(user),
                   "--output-directory", str(output / "results"),
                   "--temp-directory", str(output / "temporary")]
        result = run_diagnostic(command, [source, python.parent.parent.resolve(), Path(base).resolve()],
                                output, timeout=120)
        print(result.stdout, end="")
        print(result.stderr, end="", file=sys.stderr)
        if result.returncode:
            return result.returncode
        if not startup_valid(result, pin["release"].removeprefix("v")):
            print("Démarrage incomplet : version, GPU ou modules intégrés non validés.", file=sys.stderr)
            return 1
        gpu = run_diagnostic([str(python), "-B", str(project / "scripts/check_mps.py")],
                             [python.parent.parent.resolve(), Path(base).resolve(), project / "scripts/check_mps.py"],
                             output, timeout=30)
        print(gpu.stdout, end="")
        print(gpu.stderr, end="", file=sys.stderr)
        if gpu.returncode:
            return gpu.returncode
        print(f"Test de démarrage terminé pour {pin['release']} ({revision}).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
