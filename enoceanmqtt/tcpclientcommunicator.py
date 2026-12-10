
# -*- encoding: utf-8 -*-
from __future__ import print_function, unicode_literals, division, absolute_import
import logging
import socket
import time


from enocean.communicators.communicator import Communicator
from enocean.protocol.constants import PACKET
from enocean.protocol.packet import Packet


class TCPClientCommunicator(Communicator):
    ''' Socket communicator class for EnOcean radio '''
    logger = logging.getLogger('enocean.communicators.TCPClientCommunicator')
    RECONNECT_DELAY = 1
    RESPONSE_TIMEOUT = 3

    def __init__(self, host='', port=9637):
        super(TCPClientCommunicator, self).__init__()
        self.host = host
        self.port = port
        self.sock = None

    @staticmethod
    def _expects_response(packet):
        command_type = getattr(Packet, 'COMMON_COMMAND', getattr(PACKET, 'COMMON_COMMAND', None))
        return (
            command_type is not None
            and getattr(packet, 'packet_type', None) == command_type
            and getattr(packet, 'data', None)
            and packet.data[0] in (0x03, 0x08)
        )

    def run(self):
        self.logger.info('TCPClientCommunicator started')
        pending_request = None
        while not self._stop_flag.is_set():
            sock = None
            try:
                sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
                self.sock = sock
                sock.settimeout(3)
                sock.connect((self.host, self.port))
                sock.settimeout(0.5)
                self.logger.info('TCPClientCommunicator connected')
                pinged = time.time()
                response_deadline = None

                if pending_request is not None:
                    sock.sendall(bytearray(pending_request.build()))
                    response_deadline = time.monotonic() + self.RESPONSE_TIMEOUT

                while not self._stop_flag.is_set():
                    # If there's messages in transmit queue, send them.
                    while True:
                        packet = self._get_from_send_queue()
                        if not packet:
                            break
                        sock.sendall(bytearray(packet.build()))
                        pinged = time.time()
                        if self._expects_response(packet):
                            pending_request = packet
                            response_deadline = time.monotonic() + self.RESPONSE_TIMEOUT

                    try:
                        data = sock.recv(16)
                    except socket.timeout:
                        data = None

                    if data is not None:
                        if not data:
                            raise ConnectionError('TCP connection closed by gateway')
                        self._buffer.extend(bytearray(data))
                        try:
                            receive_size = self.receive.qsize()
                            self.parse()
                            if pending_request is not None:
                                with self.receive.mutex:
                                    new_packets = list(self.receive.queue)[receive_size:]
                                if any(getattr(packet, 'packet_type', None) == PACKET.RESPONSE
                                       for packet in new_packets):
                                    pending_request = None
                                    response_deadline = None
                        except Exception as e:
                            self.logger.error('Exception occured while parsing: ' + str(e))

                    if (response_deadline is not None
                            and time.monotonic() >= response_deadline):
                        raise TimeoutError('No response to gateway command')

                    if time.time() > pinged + 30:
                        self.send(Packet(PACKET.COMMON_COMMAND, data=[0x08]))
                        pinged = time.time()
            except OSError as e:
                if not self._stop_flag.is_set():
                    self.logger.warning('TCP connection failed: %s', e)
            finally:
                if sock is not None:
                    sock.close()
                self.sock = None

            if not self._stop_flag.is_set():
                self._stop_flag.wait(self.RECONNECT_DELAY)

        self.logger.info('TCPClientCommunicator stopped')
