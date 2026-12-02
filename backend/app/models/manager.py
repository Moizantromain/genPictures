"""Import local de SafeTensors avec quarantaine et registre transactionnel.

Ce composant ne charge aucun tenseur et n'exécute aucun code du modèle.
Le stockage doit appartenir à l'utilisateur et rester inaccessible au worker.
"""

import fcntl
import hashlib
import json
import os
import re
import shutil
import sqlite3
import stat
import struct
import uuid
from contextlib import contextmanager
from pathlib import Path, PurePosixPath


class ModelError(ValueError):
    """Import ou vérification refusé."""


def manifest_files(manifest: dict) -> list[dict]:
    """Valide le contrat minimal sans interpréter des instructions externes."""
    if not isinstance(manifest, dict) or manifest.get("schema_version") != 1:
        raise ModelError("Version de manifeste invalide.")
    if not isinstance(manifest.get("id"), str) or not re.fullmatch(
        r"[a-z0-9][a-z0-9_-]{0,63}", manifest["id"]
    ):
        raise ModelError("Identifiant invalide.")
    files = manifest.get("files")
    if not isinstance(files, list) or not files or len(files) > 100:
        raise ModelError("Liste de fichiers invalide.")
    paths = set()
    for entry in files:
        if not isinstance(entry, dict):
            raise ModelError("Déclaration de fichier invalide.")
        name = entry.get("path")
        if not isinstance(name, str) or not name or "\\" in name:
            raise ModelError("Chemin invalide.")
        path = PurePosixPath(name)
        if path.is_absolute() or any(part in ("", ".", "..") for part in name.split("/")):
            raise ModelError("Chemin hors stockage refusé.")
        if name in paths or path.suffix != ".safetensors" or entry.get("format") != "safetensors":
            raise ModelError("Doublon ou format non pris en charge.")
        if not isinstance(entry.get("sha256"), str) or not re.fullmatch(r"[0-9a-f]{64}", entry["sha256"]):
            raise ModelError("Empreinte SHA-256 attendue obligatoire.")
        if not isinstance(entry.get("hash_source"), str) or not entry["hash_source"].strip():
            raise ModelError("Source de l'empreinte obligatoire.")
        paths.add(name)
    return files


def unique_object(pairs: list) -> dict:
    """Refuse les clés JSON ambiguës dans les en-têtes et manifestes."""
    result = {}
    for key, value in pairs:
        if key in result:
            raise ModelError("Clé JSON dupliquée.")
        result[key] = value
    return result


def validate_safetensors(path: Path) -> None:
    """Vérifie un sous-ensemble explicite du format, avec lecture d'en-tête bornée."""
    sizes = {"F64": 8, "F32": 4, "F16": 2, "BF16": 2, "I64": 8,
             "I32": 4, "I16": 2, "I8": 1, "U8": 1, "BOOL": 1}
    try:
        with path.open("rb") as stream:
            length = struct.unpack("<Q", stream.read(8))[0]
            if not 2 <= length <= 1024 * 1024:
                raise ModelError("En-tête SafeTensors hors limite.")
            header = json.loads(stream.read(length), object_pairs_hook=unique_object)
        if not isinstance(header, dict) or not header:
            raise ModelError("En-tête SafeTensors invalide.")
        metadata = header.pop("__metadata__", {})
        if not isinstance(metadata, dict) or any(not isinstance(v, str) for v in metadata.values()):
            raise ModelError("Métadonnées invalides.")
        ranges = []
        for tensor in header.values():
            if not isinstance(tensor, dict) or tensor.get("dtype") not in sizes:
                raise ModelError("Type de tenseur non pris en charge.")
            shape = tensor.get("shape")
            offsets = tensor.get("data_offsets")
            if not isinstance(shape, list) or any(type(d) is not int or d < 0 for d in shape):
                raise ModelError("Dimensions invalides.")
            if not isinstance(offsets, list) or len(offsets) != 2 or any(type(v) is not int or v < 0 for v in offsets):
                raise ModelError("Offsets invalides.")
            count = 1
            for dimension in shape:
                count *= dimension
            start, end = offsets
            if end - start != count * sizes[tensor["dtype"]]:
                raise ModelError("Taille du tenseur invalide.")
            ranges.append((start, end))
        cursor = 0
        for start, end in sorted(ranges):
            if start != cursor:
                raise ModelError("Données discontinues ou superposées.")
            cursor = end
        if cursor != path.stat().st_size - 8 - length:
            raise ModelError("Longueur de fichier invalide.")
    except (OSError, struct.error, ValueError, TypeError, KeyError) as error:
        raise ModelError(f"SafeTensors refusé : {error}") from error


class ModelManager:
    """Sérialise les mutations et conserve l'historique local des empreintes."""

    def __init__(self, root: Path, trusted_key: str | None = None):
        self.trusted_key = trusted_key
        self.root = root.expanduser().absolute()
        project = Path(__file__).resolve().parents[3]
        if self.root.is_relative_to(project):
            raise ModelError("Le stockage doit se trouver hors du dépôt.")
        self.root.mkdir(parents=True, exist_ok=True, mode=0o700)
        if self.root.resolve() != self.root:
            raise ModelError("Les liens symboliques du stockage sont refusés.")
        os.chmod(self.root, 0o700)
        for name in ("quarantine", "approved"):
            directory = self.root / name
            if directory.is_symlink():
                raise ModelError("Stockage symbolique refusé.")
            directory.mkdir(exist_ok=True, mode=0o700)
        with self._connection() as db:
            db.execute("CREATE TABLE IF NOT EXISTS models (id TEXT PRIMARY KEY, status TEXT NOT NULL, manifest TEXT NOT NULL)")
            db.execute("CREATE TABLE IF NOT EXISTS signatures (id TEXT PRIMARY KEY REFERENCES models(id), signature BLOB NOT NULL)")

    @contextmanager
    def _connection(self):
        """Ferme la connexion après validation ou annulation de la transaction."""
        database = sqlite3.connect(self.root / "registry.sqlite3")
        try:
            with database:
                yield database
        finally:
            database.close()

    @contextmanager
    def _lock(self):
        """Empêche deux processus du gestionnaire de modifier le registre simultanément."""
        with (self.root / ".lock").open("a") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            yield

    def list_models(self) -> list[dict]:
        """Retourne les métadonnées persistées sans charger les fichiers."""
        with self._connection() as db:
            return [{"id": row[0], "status": row[1]} for row in db.execute("SELECT id, status FROM models ORDER BY id")]

    def import_local(self, manifest: dict, source: Path) -> None:
        """Copie uniquement des fichiers ordinaires, avec limite de taille totale."""
        manifest = json.loads(json.dumps(manifest), object_pairs_hook=unique_object)
        files = manifest_files(manifest)
        source = source.absolute()
        if source.resolve() != source or not source.is_dir():
            raise ModelError("Source invalide ou symbolique.")
        model_id = manifest["id"]
        with self._lock(), self._connection() as db:
            if db.execute("SELECT 1 FROM models WHERE id=?", (model_id,)).fetchone():
                raise ModelError("Identifiant déjà importé.")
            target = self.root / "quarantine" / model_id
            if target.exists() or (self.root / "approved" / model_id).exists():
                raise ModelError("Stockage existant, récupération manuelle nécessaire.")
            staging = self.root / "quarantine" / (".import-" + uuid.uuid4().hex)
            staging.mkdir(mode=0o700)
            try:
                total = 0
                for entry in files:
                    original = source / entry["path"]
                    if original.resolve() != original:
                        raise ModelError("Lien symbolique refusé.")
                    descriptor = os.open(original, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
                    with os.fdopen(descriptor, "rb") as incoming:
                        if not stat.S_ISREG(os.fstat(incoming.fileno()).st_mode):
                            raise ModelError("Fichier non ordinaire refusé.")
                        destination = staging / entry["path"]
                        destination.parent.mkdir(parents=True, exist_ok=True)
                        with destination.open("xb") as outgoing:
                            while block := incoming.read(1024 * 1024):
                                total += len(block)
                                if total > 20 * 1024**3:
                                    raise ModelError("Limite d'import de 20 Gio dépassée.")
                                outgoing.write(block)
                staging.rename(target)
                db.execute("INSERT INTO models VALUES (?, 'quarantined', ?)", (model_id, json.dumps(manifest)))
            finally:
                if staging.exists():
                    shutil.rmtree(staging)

    def export_manifest(self, model_id: str) -> bytes:
        """Exporte la représentation exacte à signer en dehors du worker."""
        from backend.app.models.signatures import manifest_bytes

        with self._connection() as db:
            row = db.execute("SELECT manifest FROM models WHERE id=?", (model_id,)).fetchone()
            if row is None:
                raise ModelError("Modèle inconnu.")
            return manifest_bytes(json.loads(row[0]))

    def verify(self, model_id: str, approve: bool = False, signature: bytes | None = None) -> None:
        """Revérifie les octets et le format avant toute approbation locale explicite."""
        with self._lock():
            self._verify_locked(model_id, approve, signature)

    @contextmanager
    def approved_files(self, model_id: str):
        """Maintient le verrou du registre durant l'utilisation des poids revérifiés."""
        with self._lock():
            with self._connection() as db:
                row = db.execute("SELECT status FROM models WHERE id=?", (model_id,)).fetchone()
            if row is None or row[0] != "approved":
                raise ModelError("Modèle non approuvé.")
            self._verify_locked(model_id)
            manifest = json.loads(self.export_manifest(model_id))
            directory = self.root / "approved" / model_id
            yield tuple(directory / entry["path"] for entry in manifest_files(manifest))

    def _verify_locked(self, model_id: str, approve: bool = False, signature: bytes | None = None) -> None:
        """Effectue la vérification sous le verrou déjà acquis par l'appelant."""
        with self._connection() as db:
            row = db.execute("SELECT status, manifest FROM models WHERE id=?", (model_id,)).fetchone()
            if row is None:
                raise ModelError("Modèle inconnu.")
            manifest = json.loads(row[1])
            files = manifest_files(manifest)
            quarantine = self.root / "quarantine" / manifest["id"]
            approved = self.root / "approved" / manifest["id"]
            # Après une interruption entre rename et commit, le registre reste en refus.
            directory = approved if row[0] == "approved" else quarantine
            try:
                if approve or row[0] == "approved":
                    from backend.app.models.signatures import verify_signature

                    if not self.trusted_key:
                        raise ModelError("Clé publique de confiance obligatoire avant approbation.")
                    if row[0] == "approved":
                        saved = db.execute("SELECT signature FROM signatures WHERE id=?", (model_id,)).fetchone()
                        signature = saved[0] if saved else None
                    if signature is None:
                        raise ModelError("Signature locale obligatoire avant approbation.")
                    verify_signature(manifest, signature, self.trusted_key)
                if directory.resolve() != directory:
                    raise ModelError("Répertoire symbolique refusé.")
                actual = set()
                for candidate in directory.rglob("*"):
                    if candidate.is_symlink():
                        raise ModelError("Lien symbolique refusé.")
                    if candidate.is_file():
                        actual.add(candidate.relative_to(directory).as_posix())
                if actual != {entry["path"] for entry in files}:
                    raise ModelError("Inventaire de fichiers différent du manifeste.")
                for entry in files:
                    path = directory / entry["path"]
                    if path.resolve() != path or not path.is_file():
                        raise ModelError("Fichier manquant ou symbolique.")
                    with path.open("rb") as stream:
                        digest = hashlib.file_digest(stream, "sha256").hexdigest()
                    if digest != entry["sha256"]:
                        raise ModelError("Empreinte différente de la valeur attendue.")
                    validate_safetensors(path)
            except (OSError, ModelError) as error:
                db.execute("UPDATE models SET status='rejected' WHERE id=?", (model_id,))
                db.commit()
                raise ModelError(str(error)) from error
            status = "approved" if row[0] == "approved" else "verified"
            if approve and row[0] != "approved":
                if approved.exists():
                    raise ModelError("Destination déjà présente.")
                for entry in files:
                    (directory / entry["path"]).chmod(0o400)
                directory.rename(approved)
                db.execute("INSERT OR REPLACE INTO signatures VALUES (?, ?)", (model_id, signature))
                status = "approved"
            db.execute("UPDATE models SET status=? WHERE id=?", (status, model_id))
