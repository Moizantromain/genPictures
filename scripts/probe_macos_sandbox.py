"""Diagnostic expérimental de sandbox-exec sur des ressources locales factices.

Ce diagnostic ne constitue pas un adaptateur de protection pour l'inférence.
Il compare chaque tentative à un témoin exécuté sans le profil expérimental.
"""

import json
import shutil
import socket
import subprocess
import sys
import tempfile
from pathlib import Path


CHILD = r'''
import errno, json, pathlib, socket, sys
results = {}
def attempt(name, operation):
    try:
        operation()
        results[name] = "allowed"
    except OSError as error:
        results[name] = "denied" if error.errno in (errno.EPERM, errno.EACCES) else "unknown"
attempt("protected_read", lambda: pathlib.Path(sys.argv[1]).read_bytes())
attempt("protected_write", lambda: pathlib.Path(sys.argv[1]).write_bytes(b"fixture"))
for family, address in ((socket.AF_INET, "127.0.0.1"), (socket.AF_INET6, "::1")):
    suffix = "ipv4" if family == socket.AF_INET else "ipv6"
    def tcp():
        with socket.socket(family, socket.SOCK_STREAM) as connection:
            connection.settimeout(1)
            connection.connect((address, int(sys.argv[2 if family == socket.AF_INET else 3])))
    def udp():
        with socket.socket(family, socket.SOCK_DGRAM) as connection:
            connection.sendto(b"fixture", (address, 9))
    attempt("tcp_" + suffix, tcp)
    attempt("udp_" + suffix, udp)
print(json.dumps(results))
'''


def main() -> int:
    """Exécute le même programme témoin, sandboxé et comme descendant sandboxé."""
    executable = shutil.which("sandbox-exec")
    if executable is None:
        print("sandbox-exec indisponible")
        return 1
    with tempfile.TemporaryDirectory(prefix="studio-sandbox-probe-") as temporary:
        protected = Path(temporary).resolve() / "protected.txt"
        protected.write_text("fixture")
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as ipv4, socket.socket(socket.AF_INET6, socket.SOCK_STREAM) as ipv6:
            ipv6.setsockopt(socket.IPPROTO_IPV6, socket.IPV6_V6ONLY, 1)
            ipv4.bind(("127.0.0.1", 0))
            ipv6.bind(("::1", 0))
            ipv4.listen(8)
            ipv6.listen(8)
            command = [sys.executable, "-B", "-c", CHILD, str(protected), str(ipv4.getsockname()[1]), str(ipv6.getsockname()[1])]
            profile = '(version 1)(allow default)(deny network*)(deny file-read* file-write* (literal ' + json.dumps(str(protected)) + '))'
            descendant = [sys.executable, "-B", "-c", "import subprocess,sys; raise SystemExit(subprocess.call(sys.argv[1:]))", *command]
            reports = {}
            for name, invocation in (
                ("baseline", command),
                ("sandbox", [executable, "-p", profile, *command]),
                ("descendant", [executable, "-p", profile, *descendant]),
            ):
                run = subprocess.run(invocation, capture_output=True, text=True, timeout=15)
                if run.returncode:
                    print(json.dumps({"phase": name, "status": "unknown", "error": run.stderr.strip()}))
                    return 1
                reports[name] = json.loads(run.stdout)
            print(json.dumps(reports, indent=2))
            expected = reports["baseline"]
            passed = all(value == "allowed" for value in expected.values()) and all(
                reports[phase].get(name) == "denied"
                for phase in ("sandbox", "descendant") for name in expected
            )
            return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
