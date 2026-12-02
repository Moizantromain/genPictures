"""Relie le registre signé au lanceur natif et aux contrôles de protection.

Les commandes et dépendances proviennent d'adaptateurs approuvés internes.
Le navigateur ne doit jamais pouvoir fournir une commande ou une racine brute.
"""

from pathlib import Path
from threading import Event, Lock

from backend.app.models.manager import ModelManager
from backend.app.security.macos_sandbox import ExecutionCancelled, run_diagnostic
from backend.app.security.preflight import ProtectionProbe, require_protections


class WorkerBusy(RuntimeError):
    """Une tâche utilise déjà ce worker."""


class LocalWorker:
    """Une tâche synchrone, annulable, avec état reflétant l'exécution réelle."""

    def __init__(self, manager: ModelManager, probe: ProtectionProbe | None = None):
        self.manager = manager
        self.probe = probe
        self.state = "idle"
        self._active = Lock()

    def run(self, model_id: str, command: list[str], dependencies: list[Path],
            inputs: list[Path], output: Path, cancel: Event, timeout: float = 300):
        """Revérifie les poids, conserve leur verrou et surveille les protections."""
        if not self._active.acquire(blocking=False):
            raise WorkerBusy("Une tâche est déjà active.")
        try:
            self.state = "validating"
            if cancel.is_set():
                raise ExecutionCancelled("Tâche annulée avant validation.")
            require_protections(self.probe)
            with self.manager.approved_files(model_id) as weights:
                self.state = "running"
                result = run_diagnostic(
                    command, [*dependencies, *inputs, *weights], output,
                    timeout=timeout, cancel=cancel,
                    health_check=lambda: require_protections(self.probe),
                )
            self.state = "completed" if result.returncode == 0 else "failed"
            return result
        except ExecutionCancelled:
            self.state = "cancelled"
            raise
        except BaseException:
            self.state = "failed"
            raise
        finally:
            self._active.release()
