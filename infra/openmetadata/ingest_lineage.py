"""Inyecta lineage table-level en OpenMetadata: bronze → silver → gold."""

from __future__ import annotations

import json
import os
import sys
import time
from urllib import request, error

OM_HOST = os.getenv("OM_HOST", "http://openmetadata-server:8585")
OM_USER = os.getenv("OM_USER", "admin@openmetadata.org")
OM_PASS = os.getenv("OM_PASS", "admin")
API = f"{OM_HOST}/api/v1"

SERVICE_NAME = "energy-warehouse"
DATABASE_FQN = f"{SERVICE_NAME}.warehouse"

_state: dict[str, str] = {}


def _login() -> str:
    """Authenticate against OpenMetadata and cache the JWT token."""
    import base64

    payload = {
        "email": OM_USER,
        "password": base64.b64encode(OM_PASS.encode()).decode(),
    }
    data = json.dumps(payload).encode()
    req = request.Request(f"{API}/users/login", data=data, method="POST")
    req.add_header("Content-Type", "application/json")
    with request.urlopen(req) as resp:
        token = str(json.loads(resp.read())["accessToken"])
    _state["token"] = token
    return token


LINEAGE_EDGES = [
    # bronze → silver
    {
        "from": f"{DATABASE_FQN}.bronze.raw_produccion_no_convencional",
        "to": f"{DATABASE_FQN}.silver.produccion",
        "description": "Limpieza, tipado y deduplicación",
    },
    {
        "from": f"{DATABASE_FQN}.bronze.raw_listado_pozos",
        "to": f"{DATABASE_FQN}.silver.pozos",
        "description": "Limpieza y tipado de pozos",
    },
    # silver → gold dimensions
    {
        "from": f"{DATABASE_FQN}.silver.produccion",
        "to": f"{DATABASE_FQN}.gold.dim_tiempo",
        "description": "Extracción de dimensión temporal",
    },
    {
        "from": f"{DATABASE_FQN}.silver.pozos",
        "to": f"{DATABASE_FQN}.gold.dim_pozo",
        "description": "Dimensión pozo desde listado",
    },
    {
        "from": f"{DATABASE_FQN}.silver.produccion",
        "to": f"{DATABASE_FQN}.gold.dim_pozo",
        "description": "Fill de pozos faltantes desde producción",
    },
    {
        "from": f"{DATABASE_FQN}.silver.produccion",
        "to": f"{DATABASE_FQN}.gold.dim_empresa",
        "description": "Dimensión empresa",
    },
    {
        "from": f"{DATABASE_FQN}.silver.produccion",
        "to": f"{DATABASE_FQN}.gold.dim_ubicacion",
        "description": "Dimensión ubicación geográfica",
    },
    {
        "from": f"{DATABASE_FQN}.silver.produccion",
        "to": f"{DATABASE_FQN}.gold.dim_formacion",
        "description": "Dimensión formación geológica",
    },
    # silver → gold fact
    {
        "from": f"{DATABASE_FQN}.silver.produccion",
        "to": f"{DATABASE_FQN}.gold.fact_produccion",
        "description": "Fact table de producción (joins con dimensiones)",
    },
]


def _api(method: str, path: str, body: dict | None = None) -> dict:
    """Execute an authenticated API request against OpenMetadata."""
    token = _state.get("token") or _login()
    url = f"{API}{path}"
    data = json.dumps(body).encode() if body else None
    req = request.Request(url, data=data, method=method)
    req.add_header("Content-Type", "application/json")
    req.add_header("Authorization", f"Bearer {token}")
    with request.urlopen(req) as resp:
        raw = resp.read()
        return dict(json.loads(raw)) if raw else {}


def wait_for_server(timeout: int = 300) -> None:
    """Block until the OpenMetadata server responds or timeout expires."""
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            req = request.Request(f"{OM_HOST}/api/v1/system/version")
            with request.urlopen(req, timeout=5):
                return
        except OSError:
            time.sleep(5)
    print("Timeout waiting for OpenMetadata", file=sys.stderr)
    sys.exit(1)


def get_table_id(fqn: str) -> str | None:
    """Return the OpenMetadata UUID for a table FQN, or None if missing."""
    try:
        resp = _api("GET", f"/tables/name/{fqn}")
        return str(resp["id"])
    except error.HTTPError:
        print(f"  WARNING: Table not found: {fqn}")
        return None


def add_lineage_edge(from_fqn: str, to_fqn: str, description: str) -> bool:
    """Create a single lineage edge between two tables."""
    from_id = get_table_id(from_fqn)
    to_id = get_table_id(to_fqn)
    if not from_id or not to_id:
        return False

    payload = {
        "edge": {
            "fromEntity": {"id": from_id, "type": "table"},
            "toEntity": {"id": to_id, "type": "table"},
            "lineageDetails": {
                "description": description,
                "pipeline": None,
            },
        },
    }

    try:
        _api("PUT", "/lineage", payload)
        print(f"  OK: {from_fqn} → {to_fqn}")
        return True
    except error.HTTPError as e:
        print(f"  ERROR ({e.code}): {from_fqn} → {to_fqn}")
        return False


def main() -> None:
    """Inject all lineage edges into OpenMetadata."""
    wait_for_server()

    print(f"Injecting {len(LINEAGE_EDGES)} lineage edges:")
    success = 0
    for edge in LINEAGE_EDGES:
        if add_lineage_edge(edge["from"], edge["to"], edge["description"]):
            success += 1

    print(f"\nLineage: {success}/{len(LINEAGE_EDGES)} edges created")
    if success < len(LINEAGE_EDGES):
        print("Some edges failed — run metadata ingestion first, then retry.")
        sys.exit(1)


if __name__ == "__main__":
    main()
