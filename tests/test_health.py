import http.client
import socket
import unittest

from enoceanmqtt.health import LIVENESS_BIND_ADDRESS, LivenessProbe


class HealthTests(unittest.TestCase):
    def test_liveness_listens_on_container_interfaces(self):
        with socket.socket() as socket_:
            socket_.bind(("127.0.0.1", 0))
            port = socket_.getsockname()[1]

        probe = LivenessProbe({"liveness_probe": True, "liveness_probe_port": port})
        self.addCleanup(probe.close)

        self.assertEqual(probe._server.server_address[0], LIVENESS_BIND_ADDRESS)
        connection = http.client.HTTPConnection("127.0.0.1", port)
        self.addCleanup(connection.close)
        connection.request("GET", "/healthz")
        self.assertEqual(connection.getresponse().status, 200)


if __name__ == "__main__":
    unittest.main()
