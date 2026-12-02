"""Vérification Minisign avec clé publique explicitement épinglée."""

import base64
import json
import shutil
import subprocess
import tempfile
from pathlib import Path

from backend.app.models.manager import ModelError


def manifest_bytes(manifest: dict) -> bytes:
    """Produit les octets UTF-8 stables utilisés pour la signature locale."""
    return (json.dumps(manifest, sort_keys=True, ensure_ascii=False, separators=(",", ":")) + "\n").encode("utf-8")


def verify_signature(manifest: dict, signature: bytes, public_key: str) -> None:
    """Vérifie une signature bornée sans shell et sans accès à une clé privée."""
    try:
        decoded = base64.b64decode(public_key, validate=True)
    except (ValueError, TypeError) as error:
        raise ModelError("Clé publique Minisign invalide.") from error
    if len(decoded) != 42 or not signature or len(signature) > 16384:
        raise ModelError("Clé publique ou signature invalide.")
    executable = shutil.which("minisign")
    if executable is None:
        raise ModelError("Minisign indisponible : vérification refusée.")
    with tempfile.TemporaryDirectory(prefix="studio-signature-") as temporary:
        message = Path(temporary) / "manifest.json"
        detached = Path(temporary) / "manifest.minisig"
        message.write_bytes(manifest_bytes(manifest))
        detached.write_bytes(signature)
        try:
            result = subprocess.run(
                [executable, "-V", "-m", str(message), "-x", str(detached), "-P", public_key],
                stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL, timeout=15, check=False,
            )
        except (OSError, subprocess.TimeoutExpired) as error:
            raise ModelError("Vérification Minisign indisponible.") from error
    if result.returncode != 0:
        raise ModelError("Signature Minisign invalide pour la clé épinglée.")
