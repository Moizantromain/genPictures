"""Refus préalable lorsque les contrôles OS obligatoires sont indisponibles."""

from dataclasses import dataclass
from typing import Protocol

from backend.app.models.manager import ModelError, ModelManager


@dataclass(frozen=True)
class ProtectionStatus:
    """État observé à l'instant du contrôle par un adaptateur OS."""

    network: str = "unknown"
    filesystem: str = "unknown"


class ProtectionProbe(Protocol):
    """Contrat interne réservé à un contrôle OS effectif, jamais fourni par le client."""

    def inspect(self) -> ProtectionStatus:
        """Relit la politique effective et la couverture des descendants."""
        ...


def require_ready(manager: ModelManager, model_id: str, probe: ProtectionProbe | None = None) -> None:
    """Revérifie le modèle signé et exige les deux protections obligatoires.

    Le futur worker devra répéter ce contrôle avant chargement et surveiller la
    perte des protections pendant l'exécution. Aucun adaptateur OS n'est livré ici.
    """
    require_protections(probe)
    if {entry["id"]: entry["status"] for entry in manager.list_models()}.get(model_id) != "approved":
        raise ModelError("Inférence refusée : modèle non approuvé.")
    manager.verify(model_id)


def require_protections(probe: ProtectionProbe | None) -> None:
    """Relit les protections avant démarrage et pendant une tâche surveillée."""
    status = probe.inspect() if probe is not None else ProtectionStatus()
    if status.network != "enforced" or status.filesystem != "enforced":
        raise ModelError("Inférence refusée : protections réseau et fichiers non vérifiées.")
