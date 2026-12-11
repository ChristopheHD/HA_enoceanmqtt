import queue
import types
import unittest
from unittest.mock import patch

from test_bridge_state import install_fake_dependencies

install_fake_dependencies()

# pylint: disable=wrong-import-position
from enoceanmqtt import tcpclientcommunicator


class StopFlag:
    def __init__(self, stop_after_waits):
        self.stopped = False
        self.waits = 0
        self.stop_after_waits = stop_after_waits

    def is_set(self):
        return self.stopped

    def wait(self, _timeout):
        self.waits += 1
        if self.waits >= self.stop_after_waits:
            self.stopped = True
        return self.stopped


class FakeSocket:
    def __init__(self, connect_error=None, receive_data=b'', receive_error=None):
        self.connect_error = connect_error
        self.receive_data = receive_data
        self.receive_error = receive_error
        self.received = False
        self.closed = False
        self.sent = []

    def settimeout(self, _timeout):
        pass

    def connect(self, _address):
        if self.connect_error:
            raise self.connect_error

    def recv(self, _size):
        if self.receive_error:
            raise self.receive_error
        if self.receive_data and not self.received:
            self.received = True
            return self.receive_data
        if self.receive_data:
            raise ConnectionError('test socket closed after response')
        return self.receive_data

    def sendall(self, data):
        self.sent.append(data)

    def close(self):
        self.closed = True


class FakeCommandPacket:
    COMMON_COMMAND = 5

    def __init__(self, packet_type, data):
        self.packet_type = packet_type
        self.data = data

    def build(self):
        return b'command'


class TCPClientCommunicatorTests(unittest.TestCase):
    def test_reconnects_after_connect_failure_and_closed_socket(self):
        communicator = tcpclientcommunicator.TCPClientCommunicator('gateway', 5100)
        communicator._stop_flag = StopFlag(stop_after_waits=2)
        communicator._get_from_send_queue = lambda: None
        failed_socket = FakeSocket(connect_error=ConnectionRefusedError('not ready'))
        closed_socket = FakeSocket(receive_data=b'')

        with patch.object(tcpclientcommunicator.socket, 'socket',
                          side_effect=[failed_socket, closed_socket]) as create_socket:
            communicator.run()

        self.assertEqual(create_socket.call_count, 2)
        self.assertTrue(failed_socket.closed)
        self.assertTrue(closed_socket.closed)
        self.assertEqual(communicator.sock, None)

    def test_reconnects_and_retries_gateway_command_after_response_timeout(self):
        communicator = tcpclientcommunicator.TCPClientCommunicator('gateway', 5100)
        communicator._stop_flag = StopFlag(stop_after_waits=2)
        packets = iter([FakeCommandPacket(5, [0x08])])
        communicator._get_from_send_queue = lambda: next(packets, None)
        timed_out_socket = FakeSocket(receive_error=tcpclientcommunicator.socket.timeout())
        reconnected_socket = FakeSocket(receive_data=b'')

        with patch.object(tcpclientcommunicator, 'Packet', FakeCommandPacket), \
                patch.object(tcpclientcommunicator.socket, 'socket',
                             side_effect=[timed_out_socket, reconnected_socket]), \
                patch.object(tcpclientcommunicator.time, 'monotonic', side_effect=[0, 4, 8, 8]):
            communicator.run()

        self.assertEqual(timed_out_socket.sent, [b'command'])
        self.assertEqual(reconnected_socket.sent, [b'command'])
        self.assertTrue(timed_out_socket.closed)
        self.assertTrue(reconnected_socket.closed)

    def test_response_clears_watchdog_even_when_consumer_drains_queue(self):
        communicator = tcpclientcommunicator.TCPClientCommunicator('gateway', 5100)
        communicator._stop_flag = StopFlag(stop_after_waits=1)
        communicator.receive = queue.Queue()
        communicator._response_deadline = None
        communicator._buffer = []
        command = FakeCommandPacket(5, [0x03])
        packets = iter([command])

        def get_packet():
            packet = next(packets, None)
            if packet:
                communicator._response_deadline = 1
            return packet

        communicator._get_from_send_queue = get_packet
        response_socket = FakeSocket(receive_data=b'response')
        reconnected_socket = FakeSocket(receive_data=b'')

        def parse_response():
            communicator.receive.get_nowait()
            communicator._response_deadline = None

        communicator.parse = parse_response
        communicator.receive.put(types.SimpleNamespace(packet_type=2))

        with patch.object(tcpclientcommunicator, 'Packet', FakeCommandPacket), \
                patch.object(tcpclientcommunicator.socket, 'socket',
                             side_effect=[response_socket, reconnected_socket]), \
                patch.object(tcpclientcommunicator.time, 'monotonic', return_value=0):
            communicator.run()

        self.assertEqual(response_socket.sent, [b'command'])
        self.assertEqual(reconnected_socket.sent, [])
        self.assertEqual(communicator.receive.qsize(), 0)


if __name__ == '__main__':
    unittest.main()
