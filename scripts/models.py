"""Point d'entrée du gestionnaire local, à lancer avec python -m scripts.models."""

import argparse
import json
from pathlib import Path

from backend.app.models.manager import ModelError, ModelManager, unique_object


def main() -> int:
    """Exécute une seule opération explicite sur une racine hors dépôt."""
    parser = argparse.ArgumentParser(description="Gestionnaire local de modèles SafeTensors")
    parser.add_argument("--storage", type=Path, required=True)
    parser.add_argument("--trusted-key", help="Clé publique Minisign épinglée (ligne base64)")
    commands = parser.add_subparsers(dest="command", required=True)
    local = commands.add_parser("import")
    local.add_argument("manifest", type=Path)
    local.add_argument("source", type=Path)
    commands.add_parser("list")
    export = commands.add_parser("export-manifest")
    export.add_argument("id")
    for action in ("verify", "approve"):
        command = commands.add_parser(action)
        command.add_argument("id")
        if action == "approve":
            command.add_argument("--signature", required=True, type=Path)
    args = parser.parse_args()
    try:
        manager = ModelManager(args.storage, trusted_key=args.trusted_key)
        if args.command == "import":
            if args.manifest.stat().st_size > 1024 * 1024:
                raise ModelError("Manifeste trop volumineux.")
            manifest = json.loads(args.manifest.read_text(), object_pairs_hook=unique_object)
            manager.import_local(manifest, args.source)
        elif args.command == "list":
            print(json.dumps(manager.list_models(), indent=2))
        elif args.command == "export-manifest":
            print(manager.export_manifest(args.id).decode("utf-8"), end="")
        else:
            signature = None
            if args.command == "approve":
                if args.signature.stat().st_size > 16384:
                    raise ModelError("Signature trop volumineuse.")
                signature = args.signature.read_bytes()
            manager.verify(args.id, approve=args.command == "approve", signature=signature)
        return 0
    except (OSError, ValueError) as error:
        print(f"Opération refusée : {error}")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
