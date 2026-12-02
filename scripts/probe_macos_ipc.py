"""Audit de recherches Mach et connexion Unix sur des témoins contrôlés."""

import json
import socket
import subprocess
import tempfile
from pathlib import Path

from backend.app.security.macos_sandbox import run_diagnostic


CLIENT = r'''
import ctypes, errno, json, socket, subprocess, sys
library = ctypes.CDLL("/usr/lib/libSystem.B.dylib")
library.bootstrap_look_up.argtypes = [ctypes.c_uint, ctypes.c_char_p, ctypes.POINTER(ctypes.c_uint)]
bootstrap = ctypes.c_uint.in_dll(library, "bootstrap_port").value
results = {}
for name in ("com.apple.dnssd.service", "com.apple.cfprefsd.agent"):
    port = ctypes.c_uint()
    results[name] = library.bootstrap_look_up(bootstrap, name.encode(), ctypes.byref(port))
    if port.value:
        task = ctypes.c_uint.in_dll(library, "mach_task_self_").value
        library.mach_port_deallocate(task, port.value)
try:
    with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as connection:
        connection.settimeout(1)
        connection.connect(sys.argv[1])
    results["unix_socket"] = "allowed"
except OSError as error:
    results["unix_socket"] = "denied" if error.errno in (errno.EPERM, errno.EACCES) else "unknown"
print(json.dumps(results), flush=True)
if len(sys.argv) == 2:
    subprocess.run([sys.executable, "-B", __file__, *sys.argv[1:], "child"], check=True)
'''


def main() -> int:
    """Compare les codes Mach aux témoins et exige le refus du socket Unix."""
    python = Path(".venv-mps/bin/python").absolute()
    base = subprocess.run([str(python), "-B", "-c", "import sys; print(sys.base_prefix)"],
                          capture_output=True, text=True, timeout=10, check=True).stdout.strip()
    # Le chemin court évite la limite macOS de longueur des adresses AF_UNIX.
    with tempfile.TemporaryDirectory(prefix="ipc-", dir="/private/tmp") as temporary:
        root = Path(temporary).resolve()
        inputs, output = root / "inputs", root / "output"
        inputs.mkdir()
        output.mkdir()
        client = inputs / "probe.py"
        client.write_text(CLIENT)
        address = str(inputs / "service.sock")
        with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as server:
            server.bind(address)
            server.listen(8)
            command = [str(python), "-B", str(client), address]
            baseline = subprocess.run(command, capture_output=True, text=True, timeout=10)
            sandbox = run_diagnostic(command, [python.parent.parent.resolve(), Path(base).resolve(), inputs], output)
        for name, result in (("baseline", baseline), ("sandbox", sandbox)):
            print(name, result.stdout.strip())
            if result.returncode:
                print(result.stderr)
                return 1
        before = [json.loads(line) for line in baseline.stdout.splitlines()]
        after = [json.loads(line) for line in sandbox.stdout.splitlines()]
        if len(before) != 2 or len(after) != 2:
            return 1
        for initial, confined in zip(before, after):
            if initial["unix_socket"] != "allowed" or confined["unix_socket"] != "denied":
                return 1
            for name in ("com.apple.dnssd.service", "com.apple.cfprefsd.agent"):
                if initial[name] != 0 or confined[name] != 1100:
                    print(name, "couverture inconnue: témoin ou refus Mach inattendu")
                    return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
