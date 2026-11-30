# Copyright (c) 2026. See LICENSE for further details.
"""Small in-memory HTTP liveness endpoint for the bridge."""
import http.server
import json
import logging
import threading
from http import HTTPStatus

LIVENESS_BIND_ADDRESS = "0.0.0.0"


def _as_bool(value, default=False):
    """Convert configuration values to a boolean."""
    if value is None:
        return default
    if isinstance(value, bool):
        return value
    return str(value).strip().lower() in ("true", "1", "yes", "on")


class _HealthRequestHandler(http.server.BaseHTTPRequestHandler):
    """Serve only the health endpoint and keep the server quiet."""

    def do_GET(self):  # noqa: N802 - required by BaseHTTPRequestHandler
        if self.path not in ("/healthz", "/readyz"):
            self.send_error(HTTPStatus.NOT_FOUND)
            return

        body = json.dumps(self.server.liveness_probe.status()).encode("utf-8")
        ready = self.server.liveness_probe.is_ready()
        self.send_response(
            HTTPStatus.OK
            if self.path == "/healthz" or ready
            else HTTPStatus.SERVICE_UNAVAILABLE
        )
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def do_HEAD(self):  # noqa: N802 - required by BaseHTTPRequestHandler
        self.do_GET()

    def log_message(self, _format, *_args):
        return


class _HealthHTTPServer(http.server.ThreadingHTTPServer):
    allow_reuse_address = True
    daemon_threads = True


class LivenessProbe:
    """Expose liveness and readiness status on all container interfaces."""

    def __init__(self, config):
        self.enabled = _as_bool(config.get("liveness_probe"), default=False)
        self.port = int(config.get("liveness_probe_port", 8080))
        if not 1 <= self.port <= 65535:
            raise ValueError("liveness_probe_port must be between 1 and 65535")

        self._mqtt_connected = False
        self._stopping = False
        self._server = None
        self._thread = None

        if not self.enabled:
            return

        self._server = _HealthHTTPServer((LIVENESS_BIND_ADDRESS, self.port), _HealthRequestHandler)
        self._server.liveness_probe = self
        self._thread = threading.Thread(
            target=self._server.serve_forever,
            name="enoceanmqtt-liveness",
            daemon=True,
        )
        self._thread.start()
        logging.info("Liveness probe enabled on %s:%d/healthz", LIVENESS_BIND_ADDRESS, self.port)

    def set_mqtt_connected(self, connected):
        """Update the MQTT state returned by the health endpoints."""
        self._mqtt_connected = bool(connected)

    def status(self):
        """Return the extensible JSON status payload."""
        return {"mqtt_connected": self._mqtt_connected}

    def is_ready(self):
        """Return whether the bridge is ready to serve MQTT-backed traffic."""
        return self.enabled and not self._stopping and self._mqtt_connected

    def close(self):
        """Stop the liveness server during a clean shutdown."""
        if self._server is None:
            return
        self._stopping = True
        self._server.shutdown()
        self._server.server_close()
        self._server = None
        self._thread = None
