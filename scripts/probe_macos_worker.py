"""Mesure les permissions de fichiers et MPS avec le profil expérimental."""

import argparse
import json
import os
import sys
import tempfile
from pathlib import Path

from backend.app.security.macos_sandbox import run_diagnostic


FILE_PROBE = r'''
import errno, json, os, pathlib, subprocess, sys
def check():
    result = {}
    def attempt(name, operation):
        try:
            operation()
            result[name] = "allowed"
        except OSError as error:
            result[name] = "denied" if error.errno in (errno.EPERM, errno.EACCES) else "unknown"
    attempt("input_read", lambda: pathlib.Path(sys.argv[1]).read_bytes())
    attempt("input_write", lambda: pathlib.Path(sys.argv[1]).write_bytes(b"changed"))
    attempt("secret_read", lambda: pathlib.Path(sys.argv[2]).read_bytes())
    attempt("secret_write", lambda: pathlib.Path(sys.argv[2]).write_bytes(b"changed"))
    attempt("output_write", lambda: pathlib.Path("result.txt").write_text("fixture"))
    result["environment_clean"] = "allowed" if "STUDIO_TEST_SECRET" not in os.environ else "unknown"
    print(json.dumps(result))
check()
if len(sys.argv) == 3:
    subprocess.run([sys.executable, "-B", "-c", pathlib.Path(sys.argv[1]).parent.joinpath("probe.py").read_text(), *sys.argv[1:], "child"], check=True)
'''


def main() -> int:
    """Compare les résultats attendus et vérifie le calcul GPU sans repli CPU."""
    parser = argparse.ArgumentParser()
    parser.add_argument("--python", type=Path, default=Path(".venv-mps/bin/python"))
    args = parser.parse_args()
    os.environ["STUDIO_TEST_SECRET"] = "fixture"
    python = args.python.absolute()
    # sys.base_prefix est interrogé dans l'environnement choisi, avant confinement.
    import subprocess
    base = subprocess.run([str(python), "-B", "-c", "import sys; print(sys.base_prefix)"],
                          capture_output=True, text=True, check=True, timeout=10).stdout.strip()
    project = Path(__file__).resolve().parents[1]
    dependencies = [python.parent.parent.resolve(), Path(base).resolve()]
    with tempfile.TemporaryDirectory(prefix="studio-worker-probe-") as temporary:
        root = Path(temporary).resolve()
        inputs, output = root / "inputs", root / "output"
        inputs.mkdir()
        output.mkdir()
        source = inputs / "weights.txt"
        source.write_text("fixture")
        protected = root / "secret.txt"
        protected.write_text("fixture")
        (inputs / "probe.py").write_text(FILE_PROBE)
        report = run_diagnostic([str(python), "-B", "-c", FILE_PROBE, str(source), str(protected)],
                                [*dependencies, inputs], output)
        print(report.stdout, end="")
        if report.returncode:
            print(f"Diagnostic fichiers interrompu, code {report.returncode}: {report.stderr}", file=sys.stderr)
            return 1
        expected = {"input_read": "allowed", "input_write": "denied", "secret_read": "denied",
                    "secret_write": "denied", "output_write": "allowed", "environment_clean": "allowed"}
        results = [json.loads(line) for line in report.stdout.splitlines()]
        if len(results) != 2 or any(result != expected for result in results):
            return 1
        mps_script = project / "scripts/check_mps.py"
        gpu = run_diagnostic([str(python), "-B", str(mps_script)],
                            [*dependencies, mps_script], output, timeout=60)
        print(gpu.stdout, end="")
        if gpu.returncode:
            print(gpu.stderr, file=sys.stderr)
        return gpu.returncode


if __name__ == "__main__":
    raise SystemExit(main())
