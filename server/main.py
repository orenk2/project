import asyncio
import traceback
import time
from aioquic.asyncio import serve
from aioquic.asyncio.protocol import QuicConnectionProtocol
from aioquic.quic.configuration import QuicConfiguration
from aioquic.quic.events import StreamDataReceived
from aioquic.quic.events import ConnectionTerminated
from db.db import create_db
from db.db import add_player
from db.db import get_player_id # (username,password)
from db.db import existing_user # (username)
from db.db import load_inventory
import struct
import math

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
    "speed_boost": 10.0,  # אפשר להשתמש בבוסט מהירות פעם ב-10 שניות
    "life_boost": 15.0,   # חיים פעם ב-15 שניות
    "shield": 12.0        # מגן פעם ב-12 שניות
}
monsters = {1: (1850,2100,5,225), #mon_id : (x,y,dir,speed)
            2: (1550,2000,5,175),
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
                payload = data[6:]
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
                if got_in and players.id_exists(new_id):
                    got_in = False
                if got_in:
                    players.get(self).id = new_id
                    players.get(self).inventory = load_inventory(new_id)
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
                    player_new_id = add_player(username, password)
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
                # update last use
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
                if len(payload) != 5:
                    return
                x, y, direction = struct.unpack("!HHB", payload)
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
                # update position
                p.x, p.y, p.direction = x, y, direction

            # --- inventory ---
            elif data.startswith(b"inv "):
                self.handle_inventory_message(data[4:])
                # broadcast updated positions...

    def handle_inventory_message(self,data) -> None:
        if len(data) != 4:
            return
        action, slot1, slot2_or_item = struct.unpack("!BBH", data)
        player = players.get(self)
        if not player:
            return

        # --- Handle actions ---
        if action == 1:  # Add item
            player.add_item(slot2_or_item)

        elif action == 2:  # Remove item
            player.remove_item(slot1)

        elif action == 3:  # Swap slots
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
            client._quic.send_stream_data(stream_id, data, end_stream=True)
            client.transmit()

    @staticmethod
    def update_monsters_pos(dt):
        # Get only logged-in players
        active_players = [p for p in players.all() if p.id is not None]

        if not active_players:
            return

        for mid, (xm, ym, dirm, speed) in list(monsters.items()):

            closest_distance = None
            closest_dx = 0
            closest_dy = 0

            # Find the closest player using Player class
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

            # Movement logic
            if dx == 0 and dy == 0:
                dirm = 3  # default down
            elif abs(dx) >= abs(dy):
                if dx > 0:
                    dirm = 4  # right
                    xm += speed * dt
                else:
                    dirm = 2  # left
                    xm -= speed * dt
            else:
                if dy > 0:
                    dirm = 1  # up
                    ym += speed * dt
                else:
                    dirm = 3  # down
                    ym -= speed * dt

            xm = round(xm, 2)
            ym = round(ym, 2)

            monsters[mid] = (xm, ym, dirm, speed)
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

    @staticmethod
    def broadcast_chat(message: str):
        data = f"chat {message}".encode()
        for client in connected_clients:
            stream_id = client._quic.get_next_available_stream_id()
            client._quic.send_stream_data(stream_id, data, end_stream=True)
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