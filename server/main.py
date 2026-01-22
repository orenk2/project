import asyncio
from aioquic.asyncio import serve
from aioquic.asyncio.protocol import QuicConnectionProtocol
from aioquic.quic.configuration import QuicConfiguration
from aioquic.quic.events import StreamDataReceived

class HelloWorldServer(QuicConnectionProtocol):
    def quic_event_received(self, event):
        if isinstance(event, StreamDataReceived):
            message = event.data.decode()
            print(f"Received from client: {message}")
            if message == "bye":
                self._quic.send_stream_data(event.stream_id, b"goodbye", end_stream=True)
                self.transmit()
            else:
                self._quic.send_stream_data(event.stream_id, b"coordinates has been received", end_stream=False)
                self.transmit()

async def main():
    config = QuicConfiguration(is_client=False)
    config.load_cert_chain(certfile="cert.pem", keyfile="key.pem")

    await serve(
        "0.0.0.0",
        8080,
        configuration=config,
        create_protocol=HelloWorldServer
    )
    # keep server running
    await asyncio.get_event_loop().create_future()

if __name__ == "__main__":
    asyncio.run(main())
