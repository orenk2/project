import asyncio
from aioquic.asyncio import connect, QuicConnectionProtocol
from aioquic.quic.configuration import QuicConfiguration
from aioquic.quic.events import StreamDataReceived


class GameClient(QuicConnectionProtocol):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.players_positions = {}

    def quic_event_received(self, event):
        if isinstance(event, StreamDataReceived):
            try:
                # example server message: "1 10 20;2 15 30"
                players = event.data.decode().split(";")
                for p in players:
                    pid, x, y = p.split()
                    self.players_positions[int(pid)] = (float(x), float(y))
                print(self.players_positions)
            except Exception as e:
                print("Error parsing server broadcast:", e)

    def send_coordinates(self, x, y):
        stream_id = self._quic.get_next_available_stream_id()
        msg = f"2 {x} {y}".encode()  # 2 is this client’s ID
        self._quic.send_stream_data(stream_id, msg, end_stream=True)
        self.transmit()

async def game_loop(protocol):
    x, y = 0, 0
    while True:
        x+=1
        y-=1
        protocol.send_coordinates(x, y)
        await asyncio.sleep(0.05)  # 20 updates/sec

async def main():
    config = QuicConfiguration(is_client=True)
    config.verify_mode = False
    async with connect(
        "127.0.0.1", #write localhost for mac for windows write 127.0.0.1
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