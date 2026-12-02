"""Lanceur expérimental macOS pour des diagnostics sur données factices.

Les accès IPC restent à auditer. Ce lanceur ne déclare pas les protections
comme validées auprès du contrôle préalable d'inférence.
"""

import json
import os
import signal
import subprocess
import tempfile
import time
from pathlib import Path
from threading import Event
from typing import Callable


SYSTEM_READS = (
    "/System", "/usr", "/bin", "/sbin", "/Library/Apple",
    "/private/var/db/dyld", "/dev",
)


def canonical(path: Path) -> Path:
    """Exige un chemin existant et canonique pour éviter les alias symboliques."""
    absolute = path.absolute()
    if not absolute.exists() or absolute.resolve() != absolute:
        raise ValueError("Chemin absent ou symbolique refusé.")
    return absolute


def build_profile(read_paths: list[Path], output: Path) -> str:
    """Autorise les lectures déclarées et limite les écritures à la sortie dédiée."""
    output = canonical(output)
    if not output.is_dir():
        raise ValueError("La sortie doit être un répertoire.")
    reads = [canonical(path) for path in read_paths]
    # Empêche une sortie contenant le code, les dépendances ou les entrées.
    if any(path.is_relative_to(output) or output.is_relative_to(path) for path in reads):
        raise ValueError("Les racines de lecture et d'écriture doivent être disjointes.")
    project = Path(__file__).resolve().parents[3]
    if Path.home().resolve().is_relative_to(output) or project.is_relative_to(output):
        raise ValueError("Racine de sortie trop large.")
    if any(output.is_relative_to(Path(path)) for path in (*SYSTEM_READS, "/private/etc")):
        raise ValueError("Sortie dans un répertoire système refusée.")

    def rule(operation: str, kind: str, path: str) -> str:
        return f"(allow {operation} ({kind} {json.dumps(path, ensure_ascii=False)}))"

    rules = ["(version 1)", "(allow default)", "(deny network*)",
             "(deny mach-lookup)",
             '(allow mach-lookup (global-name "com.apple.MTLCompilerService"))',
             "(deny file-read* file-write*)", "(allow file-read-metadata)"]
    # Le chargeur Python de ce poste ouvre la racine pour résoudre ses chemins.
    # literal autorise uniquement ce répertoire, sans inclure son contenu récursif.
    rules.append(rule("file-read*", "literal", "/"))
    for path in SYSTEM_READS:
        rules.append(rule("file-read*", "subpath", path))
    # La bibliothèque mimetypes lit ce catalogue système lors du démarrage ComfyUI.
    rules.append(rule("file-read*", "literal", "/private/etc/apache2/mime.types"))
    for path in reads:
        rules.append(rule("file-read*", "subpath" if path.is_dir() else "literal", str(path)))
    rules.append(rule("file-read* file-write*", "subpath", str(output)))
    rules.append(rule("file-write*", "literal", "/dev/null"))
    return "\n".join(rules)


class ExecutionCancelled(RuntimeError):
    """Exécution interrompue à la demande de l'utilisateur."""


def run_diagnostic(command: list[str], read_paths: list[Path], output: Path,
                   timeout: float = 30, cancel: Event | None = None,
                   health_check: Callable[[], None] | None = None) -> subprocess.CompletedProcess:
    """Lance un groupe de processus avec environnement minimal et délai borné.

    Les chemins autorisés sont construits par le backend de confiance. Ils ne
    doivent jamais être transmis directement depuis une requête du navigateur.
    """
    if timeout <= 0:
        raise ValueError("Le délai doit être strictement positif.")
    if cancel is not None and cancel.is_set():
        raise ExecutionCancelled("Tâche annulée avant démarrage.")
    if health_check is not None:
        health_check()
    profile = build_profile(read_paths, output)
    environment = {
        "PATH": "/usr/bin:/bin:/usr/sbin:/sbin",
        "HOME": str(output), "TMPDIR": str(output) + "/", "LANG": "en_US.UTF-8",
        "PYTHONDONTWRITEBYTECODE": "1", "PYTORCH_ENABLE_MPS_FALLBACK": "0",
    }
    with tempfile.TemporaryDirectory(prefix="studio-profile-") as temporary:
        profile_path = Path(temporary) / "worker.sb"
        profile_path.write_text(profile)
        process = subprocess.Popen(
            ["/usr/bin/sandbox-exec", "-f", str(profile_path), *command],
            stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            text=True, env=environment, cwd=output, close_fds=True, start_new_session=True,
        )
        try:
            deadline = time.monotonic() + timeout
            while True:
                if cancel is not None and cancel.is_set():
                    raise ExecutionCancelled("Tâche annulée.")
                if health_check is not None:
                    health_check()
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    raise subprocess.TimeoutExpired(command, timeout)
                try:
                    stdout, stderr = process.communicate(timeout=min(0.1, remaining))
                    if health_check is not None:
                        health_check()
                    return subprocess.CompletedProcess(command, process.returncode, stdout, stderr)
                except subprocess.TimeoutExpired:
                    continue
        finally:
            # Les descendants ne doivent pas survivre au diagnostic, même en erreur.
            try:
                os.killpg(process.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            process.wait()
            process.stdout.close()
            process.stderr.close()
