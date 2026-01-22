import asyncio
from aioquic.asyncio import connect, QuicConnectionProtocol
from aioquic.quic.configuration import QuicConfiguration
from aioquic.quic.events import StreamDataReceived


class GameClient(QuicConnectionProtocol):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.stream_id = None

    def connection_made(self, transport):
        super().connection_made(transport)
        self.stream_id = self._quic.get_next_available_stream_id()

    def quic_event_received(self, event):
        if isinstance(event, StreamDataReceived):
            print("Server:", event.data.decode())

    def send_coordinates(self, x, y):
        stream_id = self._quic.get_next_available_stream_id()
        msg = f"{x} {y}".encode()
        self._quic.send_stream_data(stream_id, msg, end_stream=True)
        self.transmit()

async def game_loop(protocol):
    x, y = 0, 0
    while True:
        protocol.send_coordinates(x, y)
        await asyncio.sleep(0.05)  # 20 updates/sec

async def main():
    config = QuicConfiguration(is_client=True)
    config.verify_mode = False
    async with connect(
        "localhost",
        8080,
        configuration=config,
        create_protocol=GameClient,
    ) as protocol:
        await game_loop(protocol)

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        pass
