"""Diagnostic HTTP, TLS et DNS brut vers des serveurs loopback temporaires."""

import http.server
import json
import socketserver
import ssl
import subprocess
import tempfile
import threading
from contextlib import ExitStack
from pathlib import Path

from backend.app.security.macos_sandbox import run_diagnostic


CLIENT = r'''
import errno, http.client, json, pathlib, socket, ssl, subprocess, sys
results = {}
def attempt(name, operation):
    try:
        operation()
        results[name] = "allowed"
    except OSError as error:
        results[name] = "denied" if error.errno in (errno.EACCES, errno.EPERM) else "unknown"
def http_request():
    connection = http.client.HTTPConnection("127.0.0.1", int(sys.argv[1]), timeout=2)
    try:
        connection.request("GET", "/")
        assert connection.getresponse().status == 200
    finally:
        connection.close()
def https_request():
    context = ssl.create_default_context(cafile=sys.argv[4])
    connection = http.client.HTTPSConnection("127.0.0.1", int(sys.argv[2]), context=context, timeout=2)
    try:
        connection.request("GET", "/")
        assert connection.getresponse().status == 200
    finally:
        connection.close()
def dns():
    # Question DNS A pour fixture.invalid, adressée uniquement au serveur local.
    query = bytes.fromhex("123401000001000000000000") + b"\x07fixture\x07invalid\x00\x00\x01\x00\x01"
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as connection:
        connection.settimeout(2)
        connection.sendto(query, ("127.0.0.1", int(sys.argv[3])))
        response, peer = connection.recvfrom(1024)
        assert response[:2] == query[:2]
attempt("http_loopback", http_request)
attempt("https_loopback", https_request)
attempt("dns_udp_loopback", dns)
print(json.dumps(results), flush=True)
if len(sys.argv) == 5:
    subprocess.run([sys.executable, "-B", __file__, *sys.argv[1:], "child"], check=True)
'''


class HTTPFixture(http.server.BaseHTTPRequestHandler):
    """Répond sans journaliser ni accéder à des fichiers du poste."""

    def do_GET(self):
        self.send_response(200)
        self.end_headers()

    def log_message(self, *args):
        pass


class DNSFixture(socketserver.BaseRequestHandler):
    """Répond NXDOMAIN sans résoudre ou transmettre la question."""

    def handle(self):
        data, connection = self.request
        response = data[:2] + b"\x81\x83" + data[4:]
        connection.sendto(response, self.client_address)


def main() -> int:
    """Compare les témoins locaux au profil restrictif pour deux générations."""
    project = Path(__file__).resolve().parents[1]
    python = project / ".venv-mps/bin/python"
    base = subprocess.run([str(python), "-B", "-c", "import sys; print(sys.base_prefix)"],
                          capture_output=True, text=True, timeout=10, check=True).stdout.strip()
    with tempfile.TemporaryDirectory(prefix="studio-network-probe-") as temporary, ExitStack() as stack:
        root = Path(temporary).resolve()
        inputs, output = root / "inputs", root / "output"
        inputs.mkdir()
        output.mkdir()
        cert, key = inputs / "fixture.crt", root / "fixture.key"
        subprocess.run(["/usr/bin/openssl", "req", "-x509", "-newkey", "rsa:2048", "-nodes",
                        "-keyout", str(key), "-out", str(cert), "-days", "1", "-subj", "/CN=localhost",
                        "-addext", "subjectAltName=DNS:localhost,IP:127.0.0.1"],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True, timeout=15)
        http_server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), HTTPFixture)
        # Le nom local localhost est utilisé par le client pour vérifier le certificat.
        https = http.server.ThreadingHTTPServer(("127.0.0.1", 0), HTTPFixture)
        context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        context.load_cert_chain(cert, key)
        https.socket = context.wrap_socket(https.socket, server_side=True)
        dns = socketserver.ThreadingUDPServer(("127.0.0.1", 0), DNSFixture)
        for server in (http_server, https, dns):
            stack.callback(server.server_close)
            threading.Thread(target=server.serve_forever, daemon=True).start()
            stack.callback(server.shutdown)
        client = inputs / "network.py"
        client.write_text(CLIENT)
        command = [str(python), "-B", str(client), str(http_server.server_port), str(https.server_port),
                   str(dns.server_address[1]), str(cert)]
        baseline = subprocess.run(command, capture_output=True, text=True, timeout=15)
        sandbox = run_diagnostic(command, [python.parent.parent.resolve(), Path(base).resolve(), inputs], output)
        for name, result in (("baseline", baseline), ("sandbox", sandbox)):
            print(name, result.stdout.strip())
            if result.returncode:
                print(result.stderr)
                return 1
            reports = [json.loads(line) for line in result.stdout.splitlines()]
            expected = "allowed" if name == "baseline" else "denied"
            if len(reports) != 2 or any(len(report) != 3 or any(value != expected for value in report.values()) for report in reports):
                return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
