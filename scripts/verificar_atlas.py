"""Print evidence of the MongoDB deployment the project runs on.

Connects with MONGODB_URI (from .env) and reports whether it is MongoDB Atlas,
the server version, the hosts, the collections with their document counts and
validators, and the Atlas Vector Search indexes. Save the output for the report:

    python scripts/verificar_atlas.py > docs/evidencia_atlas.txt

The output never includes the user or password of the connection string.
"""

from __future__ import annotations

import os
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from dotenv import load_dotenv  # noqa: E402
from pymongo import MongoClient  # noqa: E402
from pymongo.errors import OperationFailure  # noqa: E402

load_dotenv(ROOT / ".env")


def main() -> int:
    uri = os.getenv("MONGODB_URI")
    if not uri:
        print("Defina MONGODB_URI en .env (cadena mongodb+srv:// de Atlas).")
        return 1
    database_name = os.getenv("MONGODB_DATABASE", "vector_db")
    client = MongoClient(uri, serverSelectionTimeoutMS=8000)
    hello = client.admin.command("hello")
    build = client.admin.command("buildInfo")
    hosts = hello.get("hosts") or [hello.get("me") or ":".join(map(str, client.address or ()))]
    is_atlas = any(host.endswith(".mongodb.net") or ".mongodb.net:" in host for host in hosts)

    print(f"Fecha de la verificación: {datetime.now(timezone.utc):%Y-%m-%d %H:%M UTC}")
    print(f"Despliegue: {'MongoDB Atlas' if is_atlas else 'NO es Atlas (servidor local u otro)'}")
    print(f"Versión del servidor: {build.get('version')} (gitVersion {build.get('gitVersion', '')[:12]})")
    print(f"Réplica: {hello.get('setName', 'standalone')} · nodos: {', '.join(hosts)}")
    print(f"Base de datos: {database_name}")
    print()

    database = client[database_name]
    specs = {spec["name"]: spec for spec in database.list_collections()}
    print(f"{'Colección':<28}{'Documentos':>11}  Validador")
    for name in sorted(specs):
        if name.startswith("system.") or name.startswith("fs."):
            continue
        validator = (specs[name].get("options") or {}).get("validator", {}).get("$jsonSchema")
        required = ", ".join(validator.get("required", [])) if validator else "—"
        print(f"{name:<28}{database[name].estimated_document_count():>11}  {required}")
    print()

    for collection in ("chunks", "imagenes"):
        try:
            indexes = list(database[collection].aggregate([{"$listSearchIndexes": {}}]))
        except OperationFailure as exc:
            print(f"Índices de búsqueda en {collection}: no disponibles ({exc.code}); requiere Atlas.")
            continue
        for index in indexes:
            fields = index.get("latestDefinition", {}).get("fields", [])
            vector = next((field for field in fields if field.get("type") == "vector"), {})
            filters = [field["path"] for field in fields if field.get("type") == "filter"]
            print(
                f"Índice {index.get('name')} en {collection}: estado {index.get('status')}, "
                f"{vector.get('numDimensions')} dimensiones, {vector.get('similarity')}, filtros {filters}"
            )
    client.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
