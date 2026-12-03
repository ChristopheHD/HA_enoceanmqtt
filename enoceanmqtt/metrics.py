# Copyright (c) 2026. See LICENSE for further details.
"""Prometheus metrics for the enoceanmqtt process.

The prometheus-client import is deliberately lazy. Metrics are disabled by
default, so a normal installation does not start an HTTP listener and the
core process remains usable without importing the optional instrumentation at
runtime.
"""
import logging
import time


def _as_bool(value, default=False):
    """Convert configuration values to a boolean."""
    if value is None:
        return default
    if isinstance(value, bool):
        return value
    return str(value).strip().lower() in ("true", "1", "yes", "on")


class RuntimeMetrics:
    """Expose process and bridge metrics when explicitly enabled."""

    def __init__(self, config):
        self.enabled = _as_bool(config.get("prometheus_enabled"), default=False)
        self.last_seen_enabled = self.enabled and _as_bool(
            config.get("prometheus_last_seen"), default=False
        )
        self.port = int(config.get("prometheus_port", 8000))
        if not 1 <= self.port <= 65535:
            raise ValueError("prometheus_port must be between 1 and 65535")

        self._server = None
        self._thread = None
        self._started_at = time.time()

        if not self.enabled:
            return

        try:
            from prometheus_client import Counter, Gauge, CollectorRegistry, start_http_server
            from prometheus_client.gc_collector import GCCollector
            from prometheus_client.platform_collector import PlatformCollector
            from prometheus_client.process_collector import ProcessCollector
        except ImportError as error:
            raise RuntimeError(
                "prometheus_enabled is true but prometheus-client is not installed"
            ) from error

        self.registry = CollectorRegistry()
        # Keep the standard Python/process collectors in the dedicated
        # registry so CPU, memory, GC and interpreter metrics are available
        # alongside the bridge-specific metrics.
        # Keep the standard Python process metrics under their conventional
        # names (process_cpu_seconds_total, process_open_fds, ...). The
        # bridge-specific metrics below are explicitly prefixed with
        # enoceanmqtt_.
        ProcessCollector(registry=self.registry)
        PlatformCollector(registry=self.registry)
        GCCollector(registry=self.registry)
        self.process_start_time = Gauge(
            "enoceanmqtt_bridge_start_time_seconds",
            "Unix timestamp when the enoceanmqtt bridge started.",
            registry=self.registry,
        )
        self.uptime_seconds = Gauge(
            "enoceanmqtt_uptime_seconds",
            "Time in seconds since the enoceanmqtt process started.",
            registry=self.registry,
        )
        self.mqtt_connected = Gauge(
            "enoceanmqtt_mqtt_connected",
            "Whether the MQTT client is connected (1 or 0).",
            registry=self.registry,
        )
        self.enocean_connected = Gauge(
            "enoceanmqtt_enocean_connected",
            "Whether the EnOcean communicator thread is alive (1 or 0).",
            registry=self.registry,
        )
        self.bridge_ready = Gauge(
            "enoceanmqtt_bridge_ready",
            "Whether the bridge has announced itself online (1 or 0).",
            registry=self.registry,
        )
        self.enocean_packets_received = Counter(
            "enoceanmqtt_enocean_packets_received_total",
            "Number of packets received from the EnOcean communicator.",
            ["packet_type"],
            registry=self.registry,
        )
        for packet_type in ("radio", "response", "other"):
            self.enocean_packets_received.labels(packet_type=packet_type).inc(0)
        self.mqtt_messages_received = Counter(
            "enoceanmqtt_mqtt_messages_received_total",
            "Number of MQTT messages received by the bridge.",
            registry=self.registry,
        )
        self.mqtt_messages_unhandled = Counter(
            "enoceanmqtt_mqtt_messages_unhandled_total",
            "Number of MQTT messages that did not match a configured device.",
            registry=self.registry,
        )
        self.mqtt_messages_published = Counter(
            "enoceanmqtt_mqtt_messages_published_total",
            "Number of MQTT messages successfully published by the client.",
            registry=self.registry,
        )
        self.enocean_packets_sent = Counter(
            "enoceanmqtt_enocean_packets_sent_total",
            "Number of packets sent to the EnOcean communicator.",
            registry=self.registry,
        )
        self.errors = Counter(
            "enoceanmqtt_errors_total",
            "Number of errors reported by bridge components.",
            ["component"],
            registry=self.registry,
        )
        self.last_enocean_packet_timestamp = Gauge(
            "enoceanmqtt_last_enocean_packet_timestamp_seconds",
            "Unix timestamp of the last packet received from EnOcean.",
            registry=self.registry,
        )
        self.last_mqtt_message_timestamp = Gauge(
            "enoceanmqtt_last_mqtt_message_timestamp_seconds",
            "Unix timestamp of the last MQTT message received.",
            registry=self.registry,
        )
        self.radio_messages_unmatched = Counter(
            "enoceanmqtt_radio_messages_unmatched_total",
            "Number of radio messages that did not match a configured device.",
            registry=self.registry,
        )
        self.radio_messages_ignored = Counter(
            "enoceanmqtt_radio_messages_ignored_total",
            "Number of radio messages matching an ignored configured device.",
            registry=self.registry,
        )
        if self.last_seen_enabled:
            self.device_last_seen = Gauge(
                "enoceanmqtt_device_last_seen_timestamp_seconds",
                "Unix timestamp of the last radio message received from a device.",
                ["name", "address", "rorg", "func", "type"],
                registry=self.registry,
            )

        self.process_start_time.set(self._started_at)
        self._update_uptime()
        logging.info("Prometheus metrics enabled on 0.0.0.0:%d", self.port)
        self._server, self._thread = start_http_server(
            self.port,
            addr="0.0.0.0",
            registry=self.registry,
        )

    def _update_uptime(self):
        if self.enabled:
            self.uptime_seconds.set(max(0.0, time.time() - self._started_at))

    def heartbeat(self):
        """Update metrics associated with a healthy main loop iteration."""
        self._update_uptime()

    def set_mqtt_connected(self, connected):
        if self.enabled:
            self.mqtt_connected.set(1 if connected else 0)

    def set_enocean_connected(self, connected):
        if self.enabled:
            self.enocean_connected.set(1 if connected else 0)

    def set_bridge_ready(self, ready):
        if self.enabled:
            self.bridge_ready.set(1 if ready else 0)

    def record_enocean_packet(self, packet_type):
        if self.enabled:
            self.enocean_packets_received.labels(packet_type=packet_type).inc()
            self.last_enocean_packet_timestamp.set(time.time())

    def record_radio_message_unmatched(self):
        if self.enabled:
            self.radio_messages_unmatched.inc()

    def record_radio_message_ignored(self):
        if self.enabled:
            self.radio_messages_ignored.inc()

    def record_device_last_seen(self, name, address, rorg, func, device_type):
        if self.last_seen_enabled:
            self.device_last_seen.labels(
                name=name,
                address=address,
                rorg=rorg,
                func=func,
                type=device_type,
            ).set(time.time())

    def record_mqtt_message(self, handled):
        if self.enabled:
            self.mqtt_messages_received.inc()
            self.last_mqtt_message_timestamp.set(time.time())
            if not handled:
                self.mqtt_messages_unhandled.inc()

    def record_mqtt_publish(self):
        if self.enabled:
            self.mqtt_messages_published.inc()

    def record_enocean_send(self):
        if self.enabled:
            self.enocean_packets_sent.inc()

    def record_error(self, component):
        if self.enabled:
            self.errors.labels(component=component).inc()

    def close(self):
        """Stop the metrics HTTP server during a clean shutdown."""
        if self._server is None:
            return
        self._server.shutdown()
        self._server.server_close()
        self._server = None
        self._thread = None
