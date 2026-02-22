import asyncio
from aioquic.asyncio import serve
from aioquic.asyncio.protocol import QuicConnectionProtocol
from aioquic.quic.configuration import QuicConfiguration
from aioquic.quic.events import StreamDataReceived
import sqlite3
from pathlib import Path
from db.db import create_db
from db.db import Add_player
from db.db import change_player_place # (player_id,x,y)
from db.db import get_player_position # (player_id)
import tkinter as tk

connected_clients = set()
clients_coordinates = {}
existing_users = {'ADAM1' : '2009', 'ADAM2' : '22/3', '':''}#dict for now, instead of data base


class GameServer(QuicConnectionProtocol):
    def connection_made(self, transport):
        super().connection_made(transport)
        player_new_id = Add_player()
        print("New player:", player_new_id)
        print(str(self))
        connected_clients.add(self)  # add this client
        print(f"Client connected. Total: {len(connected_clients)}")

    def quic_event_received(self, event):
        if isinstance(event, StreamDataReceived):
            msg = event.data.decode().split(" ")
            # try:
            print(msg)
            if msg[0]== "login":
                username = msg[1]
                password = msg[2]

                got_in = None
                for user in existing_users:

                    if username == user and password == existing_users[
                        user]:  # means user exists and password is right
                        got_in = True
                msg = f"login {got_in}".encode()
                self._quic.send_stream_data(event.stream_id,msg,end_stream=False)
                self.transmit()
            elif  msg[0]== "signup":
                username = msg[1]
                password = msg[2]
                confirm_password = msg[3]
                confirmed = True

                for user in existing_users:#existing_users is a dict for now and not a db check
                    if username == user:
                        confirmed = False
                        break
                if password != confirm_password or password == '' or username == '':
                    confirmed = False

                msg = f"signup {confirmed}".encode()
                self._quic.send_stream_data(event.stream_id, msg, end_stream=False)
                self.transmit()
            else:
                player_id = int(msg[0])
                x, y = float(msg[1]), float(msg[2])
                change_player_place(player_id,x,y)
                cords = get_player_position(player_id)
                print(cords)
                clients_coordinates[player_id] = (x, y)
                # broadcast updated positions
                self.broadcast_positions() # IDK what that shit is, but it crushes the whole code
                # except Exception as error:
                    # print("Error parsing message:", error)
    def broadcast_positions(self):
        # create a simple string of all positions
        # format: "id1 x1 y1;id2 x2 y2;..."
        data = ";".join(f"{pid} {x} {y}" for pid, (x, y) in clients_coordinates.items())
        data_bytes = data.encode()
        for client in connected_clients:
            stream_id = client._quic.get_next_available_stream_id()
            client._quic.send_stream_data(stream_id, data_bytes, end_stream=True)
            client.transmit()


async def main():
    print("Starting server")
    config = QuicConfiguration(is_client=False)
    config.load_cert_chain(certfile="cert.pem", keyfile="key.pem")

    await serve(
        "0.0.0.0",
        9999,
        configuration=config,
        create_protocol=GameServer
    )
    # keep server running
    await asyncio.get_event_loop().create_future()

if __name__ == "__main__":
    create_db()
    try:
        asyncio.run(main())
    except (KeyboardInterrupt, asyncio.CancelledError):
        pass
