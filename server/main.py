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
from db.db import get_player_id # (username,password)
from db.db import existing_user # (username)
import tkinter as tk

connected_clients = set()
clients_coordinates = {}
connection = {}


class GameServer(QuicConnectionProtocol):
    def connection_made(self, transport):
        super().connection_made(transport)
        connected_clients.add(self)  # add this client
        print(f"Client connected. Total: {len(connected_clients)}")

    def quic_event_received(self, event):
        if isinstance(event, StreamDataReceived):
            msg = event.data.decode().split(" ")
            # try:
            if msg[0]== "login":
                username = msg[1]
                password = msg[2]

                got_in = True
                new_id = get_player_id(username,password)
                if new_id == None:
                    got_in = False
                if got_in and new_id in connection.values():
                    got_in = False
                if got_in == True:
                    print("returning player:", new_id[0])
                    connection[self] = new_id[0]
                msg = f"login {got_in}".encode()
                self._quic.send_stream_data(event.stream_id,msg,end_stream=False)
                self.transmit()
            elif  msg[0]== "signup":
                username = msg[1]
                password = msg[2]
                confirm_password = msg[3]
                confirmed = True

                user = existing_user(username)
                if user != None:
                    confirmed = False
                if password != confirm_password or password == '' or username == '':
                    confirmed = False

                msg = f"signup {confirmed}".encode()
                self._quic.send_stream_data(event.stream_id, msg, end_stream=False)
                self.transmit()
                if confirmed == True:
                    player_new_id = Add_player(username, password)
                    print("New player:", player_new_id)
            elif msg[0]== "move":
                x, y = float(msg[1]), float(msg[2])
                id = connection[self]
                change_player_place(id,x,y)
                cords = get_player_position(id)
                clients_coordinates[id] = (x, y)
                # broadcast updated positions
                self.broadcast_positions()
                # except Exception as error:
                    # print("Error parsing message:", error)

    def broadcast_positions(self):
        # iterate over all connected clients
        for client in connected_clients:
            # create a string of all positions **except this client**
            data = ";".join(
                f"{x} {y}"
                for pid, (x, y) in clients_coordinates.items()
            )
            data_bytes = data.encode()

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