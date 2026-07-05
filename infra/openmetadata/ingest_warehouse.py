"""Registra el warehouse en OpenMetadata y cataloga tablas vía API."""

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

WH_HOST = os.getenv("WAREHOUSE_HOST", "warehouse")
WH_PORT = os.getenv("WAREHOUSE_PORT", "5432")
WH_DB = os.getenv("WAREHOUSE_DB", "warehouse")
WH_USER = os.getenv("WAREHOUSE_USER", "warehouse")
WH_PASS = os.getenv("WAREHOUSE_PASSWORD", "warehouse_dev")

SERVICE_NAME = "energy-warehouse"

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
    print("Authenticated with OpenMetadata")
    return token


def _api(method: str, path: str, body: dict | None = None) -> dict:
    """Execute an authenticated API request against OpenMetadata."""
    token = _state.get("token") or _login()
    url = f"{API}{path}"
    data = json.dumps(body).encode() if body else None
    req = request.Request(url, data=data, method=method)
    req.add_header("Content-Type", "application/json")
    req.add_header("Authorization", f"Bearer {token}")
    with request.urlopen(req) as resp:
        return dict(json.loads(resp.read()))


def _api_safe(method: str, path: str, body: dict | None = None) -> dict | None:
    """Call _api but return None on HTTP 409 (already exists)."""
    try:
        return _api(method, path, body)
    except error.HTTPError as e:
        if e.code == 409:
            return None
        body_text = e.read().decode() if e.fp else ""
        print(f"  API error {e.code}: {body_text[:300]}")
        raise


def wait_for_server(timeout: int = 300) -> None:
    """Block until the OpenMetadata server responds or timeout expires."""
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            req = request.Request(f"{OM_HOST}/api/v1/system/version")
            with request.urlopen(req, timeout=5):
                print("OpenMetadata server is ready")
                return
        except OSError:
            time.sleep(5)
    print("Timeout waiting for OpenMetadata", file=sys.stderr)
    sys.exit(1)


def create_database_service() -> dict:
    """Register the Postgres database service in OpenMetadata."""
    payload = {
        "name": SERVICE_NAME,
        "serviceType": "Postgres",
        "connection": {
            "config": {
                "type": "Postgres",
                "scheme": "postgresql+psycopg2",
                "hostPort": f"{WH_HOST}:{WH_PORT}",
                "username": WH_USER,
                "authType": {"password": WH_PASS},
                "database": WH_DB,
                "ingestAllDatabases": False,
            }
        },
    }
    result = _api_safe("PUT", "/services/databaseServices", payload)
    if result:
        print(f"Database service created: {result['id']}")
        return result
    svc = _api("GET", f"/services/databaseServices/name/{SERVICE_NAME}")
    print(f"Database service exists: {svc['id']}")
    return svc


def create_database() -> dict:
    """Register the warehouse database under the service."""
    payload = {
        "name": WH_DB,
        "service": SERVICE_NAME,
    }
    result = _api_safe("PUT", "/databases", payload)
    if result:
        print(f"Database registered: {result['fullyQualifiedName']}")
        return result
    db = _api("GET", f"/databases/name/{SERVICE_NAME}.{WH_DB}")
    print(f"Database exists: {db['fullyQualifiedName']}")
    return db


def create_schema(schema_name: str) -> dict:
    """Register a database schema (bronze/silver/gold) in OpenMetadata."""
    fqn = f"{SERVICE_NAME}.{WH_DB}.{schema_name}"
    payload = {
        "name": schema_name,
        "database": f"{SERVICE_NAME}.{WH_DB}",
    }
    result = _api_safe("PUT", "/databaseSchemas", payload)
    if result:
        print(f"  Schema registered: {result['fullyQualifiedName']}")
        return result
    s = _api("GET", f"/databaseSchemas/name/{fqn}")
    print(f"  Schema exists: {s['fullyQualifiedName']}")
    return s


def create_table(schema_name: str, table_name: str, columns: list[dict]) -> dict:
    """Register a table with its columns in OpenMetadata."""
    fqn = f"{SERVICE_NAME}.{WH_DB}.{schema_name}"
    payload = {
        "name": table_name,
        "databaseSchema": fqn,
        "columns": columns,
    }
    result = _api_safe("PUT", "/tables", payload)
    if result:
        print(f"    Table: {result['fullyQualifiedName']}")
        return result
    t = _api("GET", f"/tables/name/{fqn}.{table_name}")
    print(f"    Table exists: {t['fullyQualifiedName']}")
    return t


TABLES = {
    "bronze": {
        "raw_produccion_no_convencional": [
            {"name": "_load_date", "dataType": "DATE"},
            {"name": "_loaded_at", "dataType": "TIMESTAMP"},
            {"name": "_source_url", "dataType": "STRING"},
            {"name": "idpozo", "dataType": "STRING"},
            {"name": "anio", "dataType": "STRING"},
            {"name": "mes", "dataType": "STRING"},
            {"name": "prod_pet", "dataType": "STRING"},
            {"name": "prod_gas", "dataType": "STRING"},
            {"name": "prod_agua", "dataType": "STRING"},
            {"name": "empresa", "dataType": "STRING"},
            {"name": "cuenca", "dataType": "STRING"},
            {"name": "provincia", "dataType": "STRING"},
        ],
        "raw_listado_pozos": [
            {"name": "_load_date", "dataType": "DATE"},
            {"name": "_loaded_at", "dataType": "TIMESTAMP"},
            {"name": "_source_url", "dataType": "STRING"},
            {"name": "idpozo", "dataType": "STRING"},
            {"name": "sigla", "dataType": "STRING"},
            {"name": "cuenca", "dataType": "STRING"},
            {"name": "provincia", "dataType": "STRING"},
            {"name": "profundidad", "dataType": "STRING"},
        ],
    },
    "silver": {
        "produccion": [
            {"name": "idpozo", "dataType": "INT"},
            {"name": "anio", "dataType": "SMALLINT"},
            {"name": "mes", "dataType": "SMALLINT"},
            {"name": "periodo", "dataType": "DATE"},
            {"name": "idempresa", "dataType": "STRING"},
            {"name": "empresa", "dataType": "STRING"},
            {"name": "prod_pet", "dataType": "NUMERIC"},
            {"name": "prod_gas", "dataType": "NUMERIC"},
            {"name": "prod_agua", "dataType": "NUMERIC"},
            {"name": "cuenca", "dataType": "STRING"},
            {"name": "provincia", "dataType": "STRING"},
            {"name": "formacion", "dataType": "STRING"},
            {"name": "formprod", "dataType": "STRING"},
            {"name": "_load_date", "dataType": "DATE"},
            {"name": "_loaded_at", "dataType": "TIMESTAMP"},
        ],
        "pozos": [
            {"name": "idpozo", "dataType": "INT"},
            {"name": "sigla", "dataType": "STRING"},
            {"name": "cuenca", "dataType": "STRING"},
            {"name": "provincia", "dataType": "STRING"},
            {"name": "profundidad", "dataType": "NUMERIC"},
            {"name": "coordenadax", "dataType": "DOUBLE"},
            {"name": "coordenaday", "dataType": "DOUBLE"},
            {"name": "_load_date", "dataType": "DATE"},
            {"name": "_loaded_at", "dataType": "TIMESTAMP"},
        ],
    },
    "gold": {
        "dim_tiempo": [
            {"name": "periodo", "dataType": "DATE"},
            {"name": "anio", "dataType": "SMALLINT"},
            {"name": "mes", "dataType": "SMALLINT"},
            {"name": "trimestre", "dataType": "SMALLINT"},
            {"name": "semestre", "dataType": "SMALLINT"},
            {"name": "nombre_mes", "dataType": "STRING"},
        ],
        "dim_pozo": [
            {"name": "pozo_sk", "dataType": "INT"},
            {"name": "idpozo", "dataType": "INT"},
            {"name": "sigla", "dataType": "STRING"},
            {"name": "profundidad", "dataType": "NUMERIC"},
            {"name": "coordenadax", "dataType": "DOUBLE"},
            {"name": "coordenaday", "dataType": "DOUBLE"},
            {"name": "clasificacion", "dataType": "STRING"},
        ],
        "dim_empresa": [
            {"name": "empresa_sk", "dataType": "INT"},
            {"name": "idempresa", "dataType": "STRING"},
            {"name": "empresa", "dataType": "STRING"},
            {"name": "sigla", "dataType": "STRING"},
        ],
        "dim_ubicacion": [
            {"name": "ubicacion_sk", "dataType": "INT"},
            {"name": "cuenca", "dataType": "STRING"},
            {"name": "provincia", "dataType": "STRING"},
            {"name": "areapermisoconcesion", "dataType": "STRING"},
            {"name": "areayacimiento", "dataType": "STRING"},
        ],
        "dim_formacion": [
            {"name": "formacion_sk", "dataType": "INT"},
            {"name": "formacion", "dataType": "STRING"},
            {"name": "formprod", "dataType": "STRING"},
        ],
        "fact_produccion": [
            {"name": "pozo_sk", "dataType": "INT"},
            {"name": "empresa_sk", "dataType": "INT"},
            {"name": "ubicacion_sk", "dataType": "INT"},
            {"name": "formacion_sk", "dataType": "INT"},
            {"name": "periodo", "dataType": "DATE"},
            {"name": "prod_pet", "dataType": "NUMERIC"},
            {"name": "prod_gas", "dataType": "NUMERIC"},
            {"name": "prod_agua", "dataType": "NUMERIC"},
            {"name": "iny_agua", "dataType": "NUMERIC"},
            {"name": "iny_gas", "dataType": "NUMERIC"},
            {"name": "tef", "dataType": "NUMERIC"},
            {"name": "vida_util", "dataType": "NUMERIC"},
            {"name": "tipoextraccion", "dataType": "STRING"},
            {"name": "tipoestado", "dataType": "STRING"},
            {"name": "tipo_de_recurso", "dataType": "STRING"},
        ],
    },
}


def main() -> None:
    """Register all warehouse schemas and tables in OpenMetadata."""
    wait_for_server()
    create_database_service()
    create_database()

    for schema_name, tables in TABLES.items():
        create_schema(schema_name)
        for table_name, columns in tables.items():
            create_table(schema_name, table_name, columns)

    print("\nWarehouse catalog complete!")


if __name__ == "__main__":
    main()
