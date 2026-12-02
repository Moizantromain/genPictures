"""Diagnostics natifs d'annulation, expiration et perte de protection simulée."""

import subprocess
import tempfile
import threading
import time
from pathlib import Path

from backend.app.security.macos_sandbox import ExecutionCancelled, run_diagnostic


HEARTBEAT = r'''
import pathlib, subprocess, sys, time
child = "import pathlib,time; p=pathlib.Path('heartbeat'); n=0\nwhile True:\n n+=1; p.write_text(str(n)); time.sleep(0.02)"
subprocess.Popen([sys.executable, "-B", "-c", child])
while True:
    time.sleep(1)
'''


def main() -> int:
    """Exige l'arrêt du processus et de l'activité de son descendant."""
    python = Path(".venv-mps/bin/python").absolute()
    base = subprocess.run([str(python), "-B", "-c", "import sys; print(sys.base_prefix)"],
                          capture_output=True, text=True, timeout=10, check=True).stdout.strip()
    with tempfile.TemporaryDirectory(prefix="studio-lifecycle-") as temporary:
        root = Path(temporary).resolve()
        for scenario in ("cancel", "timeout", "protection_lost"):
            output = root / scenario
            output.mkdir()
            marker = output / "heartbeat"
            cancel = threading.Event()
            finished = threading.Event()

            def cancel_when_started():
                while not finished.wait(0.02):
                    if marker.exists():
                        cancel.set()
                        return

            def health_check():
                if scenario == "protection_lost" and marker.exists():
                    raise PermissionError("Perte de protection simulée pour le diagnostic.")

            thread = threading.Thread(target=cancel_when_started, daemon=True)
            if scenario == "cancel":
                thread.start()
            expected = {"cancel": ExecutionCancelled, "timeout": subprocess.TimeoutExpired,
                        "protection_lost": PermissionError}[scenario]
            try:
                run_diagnostic([str(python), "-B", "-c", HEARTBEAT],
                               [python.parent.parent.resolve(), Path(base).resolve()], output,
                               timeout=1 if scenario == "timeout" else 10,
                               cancel=cancel, health_check=health_check)
            except expected:
                if not marker.exists():
                    print(scenario, "unknown: le descendant n'a pas démarré")
                    return 1
                before = marker.read_bytes()
                time.sleep(0.2)
                if marker.read_bytes() != before:
                    print(scenario, "échec: activité du descendant après arrêt")
                    return 1
                print(scenario, "arrêt confirmé, activité du descendant interrompue")
            else:
                return 1
            finally:
                finished.set()
                if scenario == "cancel":
                    thread.join(timeout=1)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
