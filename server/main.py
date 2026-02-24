import asyncio
from aioquic.asyncio import serve
from aioquic.asyncio.protocol import QuicConnectionProtocol
from aioquic.quic.configuration import QuicConfiguration
from aioquic.quic.events import StreamDataReceived
from aioquic.quic.events import ConnectionTerminated
#import sqlite3
#from pathlib import Path
from db.db import create_db
from db.db import Add_player
#from db.db import change_player_place # (player_id,x,y)
#from db.db import get_player_position # (player_id)
from db.db import get_player_id # (username,password)
from db.db import existing_user # (username)
#import tkinter as tk
import ast

connected_clients = set()
clients_coordinates = {}
connection = {}

class GameServer(QuicConnectionProtocol):
    def connection_made(self, transport):
        super().connection_made(transport)
        connected_clients.add(self)  # add this client
        print(f"Client connected Total: {len(connected_clients)}")

    def quic_event_received(self, event):

        if isinstance(event, ConnectionTerminated):
            if self in connection:
                del clients_coordinates[connection[self]]
                del connection[self]
                connected_clients.remove(self)  # add this client
                print(f"Client connected Total: {len(connected_clients)}")
            return

        if isinstance(event, StreamDataReceived):
            msg = event.data.decode().split(" ")
            if msg[0]== "login":
                username = msg[1]
                password = msg[2]

                got_in = True
                new_id = get_player_id(username, password)
                if new_id is None:
                    got_in = False
                    new_id = 0
                else:
                    new_id = new_id[0]  # normalize type
                if got_in and new_id in connection.values():
                    got_in = False
                if got_in:
                    connection[self] = new_id
                msg = f"login {got_in} {new_id}".encode()
                self._quic.send_stream_data(event.stream_id,msg,end_stream=False)
                self.transmit()
            elif  msg[0]== "signup":
                username = msg[1]
                password = msg[2]
                confirm_password = msg[3]
                confirmed = True

                if existing_user(username):
                    confirmed = False
                if password != confirm_password or password == '' or username == '':
                    confirmed = False

                msg = f"signup {confirmed}".encode()
                self._quic.send_stream_data(event.stream_id, msg, end_stream=False)
                self.transmit()
                if confirmed:
                    player_new_id = Add_player(username, password)
                    print("New player:", player_new_id)
            elif msg[0] == "move":
                if len(msg) < 3:
                    return  # ignore incomplete packet

                x, y = float(msg[1]), float(msg[2])
                direction = str(msg[3])

                # change_player_place(id,x,y)
                clients_coordinates[connection[self]] = (x, y, direction)
                # broadcast updated positions
            elif msg[0] == "chat":
                data = msg[1:]
                joined = "".join(data)
                result = ast.literal_eval(joined)
                print(result)

                self.broadcast_chat(result)

    def broadcast_chat(self, chat):
        data = f"chat {chat}".encode()
        for client in connected_clients:
            stream_id = client._quic.get_next_available_stream_id()
            client._quic.send_stream_data(stream_id, data, end_stream=True)

        for client in connected_clients:
            client.transmit()

    def broadcast_positions(self):

        data = ";".join(
            f"{pid} {x} {y} {direction}"
            for pid, (x, y, direction) in clients_coordinates.items()
        ).encode()

        for client in connected_clients:
            stream_id = client._quic.get_next_available_stream_id()
            client._quic.send_stream_data(stream_id, data, end_stream=True)

        for client in connected_clients:
            client.transmit()

async def main():
    async def tick_loop():
        while True:
            await asyncio.sleep(0.05)
            if connected_clients:
                next(iter(connected_clients)).broadcast_positions()

    print("Starting server")

    config = QuicConfiguration(is_client=False)
    config.load_cert_chain(certfile="cert.pem", keyfile="key.pem")

    await serve(
        "0.0.0.0",
        9999,
        configuration=config,
        create_protocol=GameServer
    )

    asyncio.create_task(tick_loop())  # START LOOP FIRST

    await asyncio.get_event_loop().create_future()  # then block forever

if __name__ == "__main__":
    create_db()
    try:
        asyncio.run(main())
    except (KeyboardInterrupt, asyncio.CancelledError):
        pass