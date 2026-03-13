import asyncio
import socket
import threading
import traceback
import time
from aioquic.asyncio import serve
from aioquic.asyncio.protocol import QuicConnectionProtocol
from aioquic.quic.configuration import QuicConfiguration
from aioquic.quic.events import StreamDataReceived
from aioquic.quic.events import ConnectionTerminated
from db.db import create_db
from db.db import Add_player
from db.db import get_player_id # (username,password)
from db.db import existing_user # (username)
import struct
import math

# Load Balancer globals
lb_socket = None
SERVER_PORT = 9999

connected_clients = set()

class Players:
    def __init__(self):
        self._players = {}

    def add(self, connection):
        self._players[connection] = Player(None)

    def remove(self, connection):
        self._players.pop(connection, None)

    def get(self, connection):
        return self._players.get(connection)

    def all(self):
        return self._players.values()

    def id_exists(self, pid):
        return any(p.id == pid for p in self._players.values())

players = Players()
COOLDOWN_TIMES = {
    "speed_boost": 10.0,
    "life_boost": 15.0,
    "shield": 12.0
}
monsters = {1: (1850,2100,1,50), #mon_id : (x,y,dir,steps)
            2: (1550,2100,2,50),
            }

class Player:
    def __init__(self, player_id):
        self.id = player_id
        self.x = 1700
        self.y = 2100
        self.direction = 3
        self.inventory = [None] * 5
        self.skill_cooldowns = {"speed_boost": 0, "life_boost": 0, "shield": 0}
        self.speed_boost_end = 0

    def add_item(self, item):
        for i in range(5):
            if self.inventory[i] is None:
                self.inventory[i] = item
                return i
        return False

    def remove_item(self, slt_num):
        if 0 <= slt_num < 5:
            self.inventory[slt_num] = None
            return True
        return False

    def replace_item(self, slt_num, new_slt):
        if 0 <= slt_num < 5 and 0 <= new_slt < 5:
            if self.inventory[slt_num] is None and self.inventory[new_slt] is None:
                return False  # nothing to swap
            self.inventory[slt_num], self.inventory[new_slt] = self.inventory[new_slt], self.inventory[slt_num]
            return True
        return False

    def print_inventory(self):
        print("inventory is:", self.inventory, flush=True)


class GameServer(QuicConnectionProtocol):
    def connection_made(self, transport):
        super().connection_made(transport)
        connected_clients.add(self)
        players.add(self)
        print(f"Client connected Total: {len(connected_clients)}")

    def quic_event_received(self, event):
        if isinstance(event, ConnectionTerminated):
            connected_clients.discard(self)
            players.remove(self)
            print(
                f"Client disconnected. Reason: {event.error_code} {event.reason_phrase} Total: {len(connected_clients)}")
            return

        if isinstance(event, StreamDataReceived):
            data = event.data

            if data == b"ping":
                return

            # binary chat
            if data.startswith(b"chat"):
                header, length = struct.unpack("!4sH", data[:6])
                message = data[6:6 + length].decode("utf-8")
                print(message)
                self.broadcast_chat(message)
                return

            # --- LOGIN ---
            if data.startswith(b"login "):
                payload = data[6:]
                parts = payload.split(b" ", 1)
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
                if got_in and players.id_exists(new_id):
                    got_in = False
                if got_in:
                    players.get(self).id = new_id
                msg = f"login {got_in} {new_id}".encode()
                self._quic.send_stream_data(event.stream_id, msg, end_stream=True)
                self.transmit()

            # --- SIGNUP ---
            elif data.startswith(b"signup "):
                payload = data[7:]
                parts = payload.split(b" ", 2)
                if len(parts) < 3:
                    return
                username = parts[0].decode()
                password = parts[1].decode()
                confirm_password = parts[2].decode()
                confirmed = True
                if existing_user(username) or password != confirm_password or password == '' or username == '':
                    confirmed = False
                msg = f"signup {confirmed}".encode()
                self._quic.send_stream_data(event.stream_id, msg, end_stream=True)
                self.transmit()
                if confirmed:
                    player_new_id = Add_player(username, password)
                    print("New player:", player_new_id)

            elif data.startswith(b"skill "):
                skill_name = data[6:].decode()
                p = players.get(self)
                if not p:
                    return
                current_time = time.time()
                last_use = p.skill_cooldowns.get(skill_name, 0)
                cooldown_needed = COOLDOWN_TIMES.get(skill_name, 0)
                if current_time - last_use < cooldown_needed:
                    remaining = int(cooldown_needed - (current_time - last_use))
                    print(f"Player {p.id}: Skill {skill_name} on cooldown ({remaining}s left)")
                    return
                p.skill_cooldowns[skill_name] = current_time
                if skill_name == "speed_boost":
                    p.speed_boost_end = current_time + 4.5
                    print(f"Player {p.id} used Speed Boost")
                elif skill_name == "life_boost":
                    print(f"Player {p.id} used Life Boost")
                elif skill_name == "shield":
                    print(f"Player {p.id} activated Shield")

            elif data.startswith(b"move "):
                payload = data[5:]
                if len(payload) != 9:
                    return
                x, y, direction = struct.unpack("!IIB", payload)
                p = players.get(self)
                if not p:
                    return
                # Anti-cheat
                old_x, old_y = p.x, p.y
                distance = math.sqrt((x - old_x) ** 2 + (y - old_y) ** 2)
                limit = 65 if time.time() < p.speed_boost_end else 27
                if distance > limit:
                    print(f"Anti-Cheat: Player {p.id} rejected! Dist: {distance:.2f}px")
                    return
                p.x, p.y, p.direction = x, y, direction

            # --- inventory ---
            elif data.startswith(b"inv "):
                self.handle_inventory_message(data[4:])

    def handle_inventory_message(self, data) -> None:
        if len(data) != 4:
            return
        action, slot1, slot2_or_item = struct.unpack("!BBH", data)
        player = players.get(self)
        if not player:
            return
        if action == 1:
            player.add_item(slot2_or_item)
        elif action == 2:
            player.remove_item(slot1)
        elif action == 3:
            player.replace_item(slot1, slot2_or_item)

    @staticmethod
    def broadcast_positions():
        data = ";".join(
            f"{p.id} {p.x} {p.y} {p.direction}"
            for p in players.all()
            if p.id is not None
        ).encode()
        for client in connected_clients:
            client.send_packet(data)

    @staticmethod
    def send_packet(data):
        for client in connected_clients:
            stream_id = client._quic.get_next_available_stream_id()
            client._quic.send_stream_data(stream_id, data, end_stream=False)
            client.transmit()

    @staticmethod
    def update_monsters_pos(dt):
        active_players = [p for p in players.all() if p.id is not None]
        if not active_players:
            return
        for mid, (xm, ym, dirm, speed) in list(monsters.items()):
            closest_distance = None
            closest_dx = 0
            closest_dy = 0
            for p in active_players:
                dx = p.x - xm
                dy = p.y - ym
                distance = math.hypot(dx, dy)
                if closest_distance is None or distance < closest_distance:
                    closest_distance = distance
                    closest_dx = dx
                    closest_dy = dy
            dx = closest_dx
            dy = closest_dy
            if dx == 0 and dy == 0:
                dirm = 3
            elif abs(dx) >= abs(dy):
                if dx > 0:
                    dirm = 4
                    xm += speed * dt
                else:
                    dirm = 2
                    xm -= speed * dt
            else:
                if dy > 0:
                    dirm = 1
                    ym += speed * dt
                else:
                    dirm = 3
                    ym -= speed * dt
            xm = round(xm, 2)
            ym = round(ym, 2)
            monsters[mid] = (xm, ym, dirm, speed)

    @staticmethod
    def broadcast_monsters_positions():
        data = "monst_pos ;" + ";".join(
            f"{mid} {int(x)} {int(y)} {direction}"
            for mid, (x, y, direction, speed) in monsters.items()
        )
        data = data.encode()
        for client in connected_clients:
            stream_id = client._quic.get_next_available_stream_id()
            client._quic.send_stream_data(stream_id, data, end_stream=False)
        for client in connected_clients:
            client.transmit()

    @staticmethod
    def broadcast_chat(message: str):
        data = f"chat {message}".encode()
        for client in connected_clients:
            stream_id = client._quic.get_next_available_stream_id()
            client._quic.send_stream_data(stream_id, data, end_stream=False)
            client.transmit()


async def main():
    async def tick_loop():
        last_tick = time.time()
        while True:
            try:
                dt = 0.05
                await asyncio.sleep(dt)

                if connected_clients:
                    GameServer.update_monsters_pos(dt)
                    GameServer.broadcast_positions()
                    GameServer.broadcast_monsters_positions()

                # Report tick time and positions to Load Balancer
                real_tick = time.time() - last_tick
                last_tick = time.time()
                tick_ms = int(real_tick * 1000)

                if lb_socket:
                    try:
                        msg = f"TICK:{SERVER_PORT}:{tick_ms}"
                        lb_socket.send((msg + "\n").encode())

                        for p in players.all():
                            if p.id is not None:
                                pos_msg = f"POS:{SERVER_PORT}:{p.id}:{int(p.x)}:{int(p.y)}"
                                lb_socket.send((pos_msg + "\n").encode())
                    except Exception:
                        pass

            except Exception:
                traceback.print_exc()

    print("Starting server")

    config = QuicConfiguration(is_client=False)
    config.load_cert_chain(certfile="cert.pem", keyfile="key.pem")
    config.idle_timeout = 3600.0

    server = await serve(
        "0.0.0.0",
        9999,
        configuration=config,
        create_protocol=GameServer
    )

    asyncio.create_task(tick_loop())

    await asyncio.get_event_loop().create_future()


# Load Balancer connection (runs in background thread)
def connect_to_load_balancer(my_port):
    global lb_socket
    while True:
        try:
            lb_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            lb_socket.connect(("127.0.0.1", 9000))
            print("Connected to Load Balancer")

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
                        for proto in list(connected_clients):
                            p = players.get(proto)
                            if p and p.id == pid:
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
                        for proto in list(connected_clients):
                            p = players.get(proto)
                            if p and p.id == pid:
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
                        for proto in list(connected_clients):
                            p = players.get(proto)
                            if p and p.id == pid:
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
        args=(SERVER_PORT,),
        daemon=True
    ).start()
    create_db()
    try:
        asyncio.run(main())
    except (KeyboardInterrupt, asyncio.CancelledError):
        pass