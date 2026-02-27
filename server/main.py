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
speed_boost_end_times = {}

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
                if len(msg) < 4: return
                new_x, new_y = float(msg[1]), float(msg[2])
                direction = str(msg[3])
                p_id = connection[self]

                if p_id in clients_coordinates:
                    import math
                    import time
                    old_x, old_y, _ = clients_coordinates[p_id]
                    #  חישוב המרחק שהשחקן עבר בעזרת פיתגורס
                    distance = math.sqrt((new_x - old_x) ** 2 + (new_y - old_y) ** 2)
                    is_boosted = p_id in speed_boost_end_times and time.time() < speed_boost_end_times[p_id]
                    limit = 65 if is_boosted else 25
                    if distance > limit:
                        # אם השחקן זז מהר מדי בלי בוסט השרת חוסם את התנועה
                        print(f"Anti-Cheat: Player {p_id} moved too fast! ({distance:.2f}px)")
                        return

                clients_coordinates[p_id] = (new_x, new_y, direction)


            elif msg[0] == "skill":
                p_id = connection.get(self)
                if p_id is None: return
                skill_name = msg[1]
                if skill_name == "speed_boost":
                    import time
                    speed_boost_end_times[p_id] = time.time() + 4.5
                    print(f"Player {p_id} speed boost authorized")
                elif skill_name == "life_boost":
                    print(f"Player {p_id} used Life Boost!")
                elif skill_name == "shield":
                    print(f"Player {p_id} activated Shield!")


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