import asyncio
import socket
import threading
import time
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
import random

lb_socket = None
SERVER_PORT = 9999
connected_clients = set()
clients_coordinates = {}
connection = {}
speed_boost_end_times = {}
skill_cooldowns = {}
COOLDOWN_TIMES = {
    "speed_boost": 10.0,  # אפשר להשתמש בבוסט מהירות פעם ב-10 שניות
    "life_boost": 15.0,   # חיים פעם ב-15 שניות
    "shield": 12.0        # מגן פעם ב-12 שניות
}
monsters = {1: (1850,2100,1,50), #mon_id : (x,y,dir,steps)
            2: (1550,2100,2,50),
            }
monster_speed = 100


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

            elif data.startswith(b"skill "):
                p_id = connection.get(self)
                if p_id is None: return

                skill_name = data[6:].decode()
                current_time = time.time()

                # אתחול נתוני הקול דאון לשחקן חדש אם הם לא קיימים
                if p_id not in skill_cooldowns:
                    skill_cooldowns[p_id] = {"speed_boost": 0, "life_boost": 0, "shield": 0}

                # בדיקה האם הסקיל בקולדאון
                last_use = skill_cooldowns[p_id].get(skill_name, 0)
                cooldown_needed = COOLDOWN_TIMES.get(skill_name, 0)

                if current_time - last_use < cooldown_needed:
                    remaining = int(cooldown_needed - (current_time - last_use))
                    print(f"Player {p_id}: Skill {skill_name} is on cooldown! ({remaining}s left)")
                    return

                skill_cooldowns[p_id][skill_name] = current_time

                if skill_name == "speed_boost":
                    speed_boost_end_times[p_id] = current_time + 4.5
                    print(f"Player {p_id} used Speed Boost (Next use in {COOLDOWN_TIMES['speed_boost']}s)")
                elif skill_name == "life_boost":
                    print(f"Player {p_id} used Life Boost! (Next use in {COOLDOWN_TIMES['life_boost']}s)")
                elif skill_name == "shield":
                    print(f"Player {p_id} activated Shield! (Next use in {COOLDOWN_TIMES['shield']}s)")
                return


            elif data.startswith(b"move "):
                payload = data[5:]
                if len(payload) != 5:
                    return
                x, y, direction = struct.unpack("!HHB", payload)
                p_id = connection.get(self)
                # אנטי צ'יט תנועת שחקן
                if p_id in clients_coordinates:
                    import math
                    #import time
                    old_x, old_y, _ = clients_coordinates[p_id]
                    distance = math.sqrt((x - old_x) ** 2 + (y - old_y) ** 2)
                    # בדיקת בוסט פעיל (הגבולות שקבעת: 25 לנורמל, 65 לבוסט)
                    is_boosted = p_id in speed_boost_end_times and time.time() < speed_boost_end_times[p_id]
                    limit = 65 if is_boosted else 25
                    if distance > limit:
                        print(f"Anti-Cheat: Player {p_id} rejected! Dist: {distance:.2f}px")
                        return  # מתעלם מהתנועה הלא חוקית
                clients_coordinates[p_id] = (x, y, direction)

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
    def update_monsters_pos(dt):
        for mid, (x,y,dir,steps) in list(monsters.items()):
            if dir == 1: #up
                y += monster_speed*dt
            elif dir == 2: #left
                x -= monster_speed*dt
            elif dir == 3: #down
                y -= monster_speed*dt
            elif dir == 4: #right
                x += monster_speed*dt

            steps -= 1
            if steps <= 0:
                dir = random.randint(1,4)
                steps = random.randint(30,60)

            monsters[mid] = (x,y,dir,steps)


    @staticmethod
    def broadcast_monsters_positions():
        data = "monst_pos ;" + ";".join(
            f"{mid} {x} {y} {direction}"
            for mid, (x, y, direction, steps) in monsters.items()
        )
        data = data.encode()

        for client in connected_clients:
            stream_id = client._quic.get_next_available_stream_id()
            client._quic.send_stream_data(stream_id, data, end_stream=True)

        for client in connected_clients:
            client.transmit()

async def main():
    async def tick_loop():
        dt = 0.05
        last_tick = time.time()
        while True:
            start_time = time.time()

            if connected_clients:
                GameServer.update_monsters_pos(dt)
                GameServer.broadcast_positions()
                GameServer.broadcast_monsters_positions()

            work_time = time.time() - start_time

            sleep_time = max(0, dt - work_time)
            await asyncio.sleep(sleep_time)

            real_tick = time.time() - last_tick
            last_tick = time.time()

            tick_ms = int(real_tick * 1000)

            if lb_socket:
                try:
                    msg = f"TICK:{SERVER_PORT}:{tick_ms}"
                    lb_socket.send((msg + "\n").encode())

                    # --- NEW: send players positions to LB ---
                    for pid, (x, y, _) in clients_coordinates.items():
                        pos_msg = f"POS:{SERVER_PORT}:{pid}:{int(x)}:{int(y)}"
                        lb_socket.send((pos_msg + "\n").encode())

                except:
                    pass



    print("Starting server")

    config = QuicConfiguration(is_client=False)
    config.load_cert_chain(certfile="cert.pem", keyfile="key.pem")

    server = await serve(
        "0.0.0.0", 9999,
        configuration=config,
        create_protocol=GameServer
    )

    asyncio.create_task(tick_loop())  # ← now runs
    await asyncio.get_event_loop().create_future()

def connect_to_load_balancer(my_port):
    global lb_socket
    while True:
        try:
            lb_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            lb_socket.connect(("127.0.0.1", 9000))

            print("Connected to Load Balancer")

            # שליחת REGISTER פעם אחת
            register_msg = f"REGISTER:{my_port}"
            lb_socket.send((register_msg + "\n").encode())


            buffer = ""

            while True:
                data = lb_socket.recv(1024)
                if not data:
                    break

                buffer += data.decode()

                while "\n" in buffer:
                    msg, buffer = buffer.split("\n", 1)
                    msg = msg.strip()

                    if msg.startswith("AUTHORITY"):
                        parts = msg.split(":")
                        pid = int(parts[1])
                        new_port = int(parts[2])

                        # שליחת הוראה לקליינט לעבור שרת
                        for proto, p in connection.items():
                            if p == pid:
                                stream_id = proto._quic.get_next_available_stream_id()
                                proto._quic.send_stream_data(
                                    stream_id,
                                    f"connect_to {new_port}".encode(),
                                    end_stream=True
                                )
                                proto.transmit()

                    elif msg.startswith("MIRROR"):
                        parts = msg.split(":")
                        pid = int(parts[1])
                        mirror_port = int(parts[2])

                        for proto, p in connection.items():
                            if p == pid:
                                stream_id = proto._quic.get_next_available_stream_id()
                                proto._quic.send_stream_data(
                                    stream_id,
                                    f"mirror_to {mirror_port}".encode(),
                                    end_stream=True
                                )
                                proto.transmit()

                    elif msg.startswith("DROP"):
                        parts = msg.split(":")
                        pid = int(parts[1])

                        for proto, p in connection.items():
                            if p == pid:
                                stream_id = proto._quic.get_next_available_stream_id()
                                proto._quic.send_stream_data(
                                    stream_id,
                                    b"drop_mirror",
                                    end_stream=True
                                )
                                proto.transmit()



        except Exception as e:
            print("Lost connection to LB, retrying...", e)
            time.sleep(3)

if __name__ == "__main__":
    threading.Thread(
        target=connect_to_load_balancer,
        args=(9999,),  # כל שרת משנה את זה לפורט שלו
        daemon=True
    ).start()
    create_db()
    try:
        start_time=time.time()
        asyncio.run(main())
    except (KeyboardInterrupt, asyncio.CancelledError):
        pass