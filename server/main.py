import asyncio
import traceback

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
import struct
#import ast
import math

connected_clients = set()
clients_coordinates = {}
connection = {}
monsters = {1: (1850,2100,5,225), #mon_id : (x,y,dir,speed)
            2: (1550,2000,5,175),
            }


class GameServer(QuicConnectionProtocol):
    def connection_made(self, transport):
        super().connection_made(transport)
        connected_clients.add(self)  # add this client
        print(f"Client connected Total: {len(connected_clients)}")

    def quic_event_received(self, event):
        if isinstance(event, ConnectionTerminated):
            if self in connection:
                pid = connection[self]
                clients_coordinates.pop(pid, None)
                del connection[self]
                connected_clients.discard(self)
                print(f"Client disconnected. Total: {len(connected_clients)}")
            return

        if isinstance(event, StreamDataReceived):
            data = event.data

            # binary chat
            if data.startswith(b"chat"):
                header, length = struct.unpack("!4sH", data[:6])  # fix: proper struct format
                message = data[6:6 + length].decode("utf-8")
                print(message)
                self.broadcast_chat(message)
                return

            # --- LOGIN ---
            if data.startswith(b"login "):
                # strip the "login " prefix
                payload = data[6:]  # everything after b"login "
                parts = payload.split(b" ", 1)  # split into username and password
                if len(parts) < 2:
                    return
                username = parts[0].decode()
                password = parts[1].decode()
                got_in = True
                new_id = get_player_id(username, password)
                if new_id is None:
                    got_in = False
                    new_id = 0
                else:
                    new_id = new_id[0]
                if got_in and new_id in connection.values():
                    got_in = False
                if got_in:
                    connection[self] = new_id
                msg = f"login {got_in} {new_id}".encode()
                self._quic.send_stream_data(event.stream_id, msg, end_stream=False)
                self.transmit()

            # --- SIGNUP ---
            elif data.startswith(b"signup "):
                payload = data[7:]  # strip "signup "
                parts = payload.split(b" ", 2)  # username, password, confirm
                if len(parts) < 3:
                    return
                username = parts[0].decode()
                password = parts[1].decode()
                confirm_password = parts[2].decode()
                confirmed = True
                if existing_user(username) or password != confirm_password or password == '' or username == '':
                    confirmed = False
                msg = f"signup {confirmed}".encode()
                self._quic.send_stream_data(event.stream_id, msg, end_stream=False)
                self.transmit()
                if confirmed:
                    player_new_id = Add_player(username, password)
                    print("New player:", player_new_id)

            # --- MOVE ---
            elif data.startswith(b"move "):
                payload = data[5:]  # everything after b"move "
                # unpack 2 bytes x, 2 bytes y, 1 byte direction
                if len(payload) != 5:
                    return  # invalid packet
                x, y, direction = struct.unpack("!HHB", payload)
                # direction is already an int (1=up, 2=left, 3=down, 4=right)
                clients_coordinates[connection[self]] = (x, y, direction)
                # broadcast updated positions...

    def broadcast_chat(self, chat):
        data = f"chat {chat}".encode()
        for client in connected_clients:
            stream_id = client._quic.get_next_available_stream_id()
            client._quic.send_stream_data(stream_id, data, end_stream=True)

        for client in connected_clients:
            client.transmit()

    @staticmethod
    def broadcast_positions():
        data = ";".join(
            f"{pid} {x} {y} {direction}"
            for pid, (x, y, direction) in clients_coordinates.items()
        ).encode()

        for client in connected_clients:
            stream_id = client._quic.get_next_available_stream_id()
            client._quic.send_stream_data(stream_id, data, end_stream=True)

        for client in connected_clients:
            client.transmit()

    @staticmethod
    def update_monsters_pos(dt,):
        if not clients_coordinates:
            return
        for mid, (xm, ym, dirm,speed) in list(monsters.items()):
            closest_p = (0,-1,0,0)# id,distance,dx,dy
            for cid, (xc,yc,dirc) in list(clients_coordinates.items()):
                dx = xc - xm
                dy = yc - ym
                distance = math.hypot(dx,dy)#calculates the distance from the monster
                if closest_p[1] == -1 or closest_p[1]> distance:
                    closest_p = (cid,distance,dx,dy)
            print(closest_p)
            cid,distance,dx,dy = closest_p
            if dx == dy and dx == 0:
                dirm = 3

            elif abs(dx)>=abs(dy):
                if dx>0:
                    dirm = 4#right
                    xm += speed*dt
                elif dx<0:
                    dirm = 2#left
                    xm -= speed * dt
            else:
                if dy>0:
                    dirm = 1#up
                    ym += speed * dt
                else:
                    dirm = 3#down
                    ym -= speed * dt
            xm = round(xm,2)
            ym = round(ym,2)
            monsters[mid] = (xm,ym,dirm,speed)

    @staticmethod
    def broadcast_monsters_positions():
        data = "monst_pos ;" + ";".join(
            f"{mid} {x} {y} {direction}"
            for mid, (x, y, direction,speed) in monsters.items()
        )
        data = data.encode()

        for client in connected_clients:
            stream_id = client._quic.get_next_available_stream_id()
            client._quic.send_stream_data(stream_id, data, end_stream=True)

        for client in connected_clients:
            client.transmit()

async def main():
    async def tick_loop():
        while True:
            try:
                dt = 0.05
                await asyncio.sleep(dt)
                if connected_clients:
                    GameServer.update_monsters_pos(dt)
                    GameServer.broadcast_positions()
                    GameServer.broadcast_monsters_positions()
            except Exception:
                traceback.print_exc()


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