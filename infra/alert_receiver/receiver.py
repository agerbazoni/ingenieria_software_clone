"""Receiver HTTP simple para inspeccionar alertas de Alertmanager."""

import json
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

HOST = "0.0.0.0"
PORT = 8085
DATA_DIR = Path("/data")
LAST_ALERTS_FILE = DATA_DIR / "last_alerts.json"


def _load_last_alerts() -> bytes:
    if LAST_ALERTS_FILE.exists():
        return LAST_ALERTS_FILE.read_bytes()
    return b'{"status":"empty","alerts":[]}'


# pylint: disable=invalid-name
class AlertReceiverHandler(BaseHTTPRequestHandler):
    """Handler HTTP que recibe y persiste el último payload de alertas."""

    server_version = "AlertReceiver/1.0"

    def _send_response(
        self,
        status: HTTPStatus,
        body: bytes,
        content_type: str = "application/json",
    ) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self) -> None:
        """Devuelve el último payload recibido o el estado de salud."""
        if self.path in {"/", "/alerts", "/alerts/latest"}:
            self._send_response(HTTPStatus.OK, _load_last_alerts())
            return

        if self.path == "/health":
            self._send_response(
                HTTPStatus.OK,
                b'{"status":"ok"}',
            )
            return

        self._send_response(
            HTTPStatus.NOT_FOUND,
            b'{"status":"not_found"}',
        )

    def do_POST(self) -> None:
        """Persiste el payload de Alertmanager recibido por webhook."""
        if self.path != "/alerts":
            self._send_response(
                HTTPStatus.NOT_FOUND,
                b'{"status":"not_found"}',
            )
            return

        content_length = int(self.headers.get("Content-Length", "0"))
        payload = self.rfile.read(content_length)

        try:
            parsed_payload = json.loads(payload.decode("utf-8") or "{}")
        except json.JSONDecodeError:
            self._send_response(
                HTTPStatus.BAD_REQUEST,
                b'{"status":"invalid_json"}',
            )
            return

        DATA_DIR.mkdir(parents=True, exist_ok=True)
        LAST_ALERTS_FILE.write_text(
            json.dumps(parsed_payload, indent=2),
            encoding="utf-8",
        )

        self._send_response(
            HTTPStatus.OK,
            b'{"status":"received"}',
        )

    # pylint: disable=arguments-differ,redefined-builtin,unused-argument
    def log_message(self, format: str, *args: object) -> None:
        """Silencia logs de acceso para no ensuciar la salida del container."""
        return


def main() -> None:
    """Levanta el server HTTP del receiver local."""
    ThreadingHTTPServer((HOST, PORT), AlertReceiverHandler).serve_forever()


if __name__ == "__main__":
    main()
