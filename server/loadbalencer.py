import socket
import threading
import time
from db.db import (
    add_player, get_player_id, existing_user,
    load_inventory, save_inventory, create_db,
    save_player_state, get_player_position,
    load_hp
)

last_resize_time = 0
RESIZE_COOLDOWN = 5
connected_servers = {}  # port -> socket
print(socket.gethostbyname(socket.gethostname()))
# =============================
# ZONE + MIRROR CONFIG
# =============================

SCREEN_SIZE = 800

MAP_WIDTH = 4800 * 16 * 4   # 307,200
MAP_HEIGHT = 2700 * 16 * 4  # 172,800

vertical_split = MAP_WIDTH // 2
horizontal_split = MAP_HEIGHT // 2

# Initial 4-server split (2x2)
server_regions = {
    9999: [0, MAP_WIDTH // 2, 0, MAP_HEIGHT // 2],
    9998: [MAP_WIDTH // 2, MAP_WIDTH, 0, MAP_HEIGHT // 2],
    9997: [0, MAP_WIDTH // 2, MAP_HEIGHT // 2, MAP_HEIGHT],
    9996: [MAP_WIDTH // 2, MAP_WIDTH, MAP_HEIGHT // 2, MAP_HEIGHT],
}

OVERLAP_SIZE = SCREEN_SIZE

player_primary = {}  # pid -> primary server port
player_mirror = {}  # pid -> mirror server port
player_mirror_exit_ticks = {}  # pid -> ticks since leaving overlap
server_load = {}  # port -> tick time
player_authority_cooldown = {}  # pid -> time.time() of last AUTHORITY command
player_mirror_cooldown = {}  # pid -> time.time() when mirrors can be created again

AUTHORITY_COOLDOWN = 1.0
MIRROR_DELAY_AFTER_AUTHORITY = 2.0

# ── DB lock (one writer at a time) ────────────────────────────────────────────
db_lock = threading.Lock()
# ──────────────────────────────────────────────────────────────────────────────


def handle_db_request(cmd, conn):
    """
    Execute a DB command requested by a game server and send DBREPLY back.

    Protocol (server → LB):
        DB:get_player_id:<username>:<password>
        DB:existing_user:<username>
        DB:add_player:<username>:<password>
        DB:load_inventory:<player_id>
        DB:save_inventory:<player_id>:<s1>:<s2>:<s3>:<s4>:<s5>

    Protocol (LB → server):
        DBREPLY:<result>\n
        where <result> is a pipe-separated list of values, or "None".
    """
    parts = cmd.split(":", 1)        # ["DB", "get_player_id:alice:secret"]
    sub = parts[1] if len(parts) > 1 else ""
    sub_parts = sub.split(":")

    op = sub_parts[0]
    result = None

    try:
        with db_lock:
            if op == "get_player_id":
                username, password = sub_parts[1], sub_parts[2]
                row = get_player_id(username, password)
                result = str(row[0]) if row else "None"

            elif op == "get_player_position":
                player_id = sub_parts[1]
                row = get_player_position(player_id)
                result = f"{row[0]}|{row[1]}" if row else "None"

            elif op == "existing_user":
                username = sub_parts[1]
                row = existing_user(username)
                result = str(row[0]) if row else "None"

            elif op == "add_player":
                username, password = sub_parts[1], sub_parts[2]
                new_id = add_player(username, password)
                result = str(new_id)

            elif op == "load_inventory":
                player_id = int(sub_parts[1])
                items = load_inventory(player_id)
                result = "|".join(str(i) for i in items)

            elif op == "save_inventory":
                player_id = int(sub_parts[1])
                items = [int(sub_parts[i]) for i in range(2, 7)]
                save_inventory(player_id, items)
                result = "ok"

            elif op == "save_player_state":
                player_id = int(sub_parts[1])
                hp = int(sub_parts[2])
                x = int(sub_parts[3])
                y = int(sub_parts[4])
                items = [int(sub_parts[i]) for i in range(5, 10)]
                save_player_state(player_id, hp, x, y, items)
                result = "ok"

            elif op == "get_player_hp":
                player_id = int(sub_parts[1])
                hp = load_hp(player_id)
                result = str(hp) if hp is not None else "30"

            else:
                result = "None"

    except Exception as e:
        print(f"[DB ERROR] {e}")
        result = "None"

    try:
        conn.send(f"DBREPLY:{result}\n".encode())
    except Exception as e:
        print(f"[DB REPLY ERROR] {e}")


def handle_server(conn, addr):
    """
    Handles a new TCP connection from a game server.
    The first message determines the channel type:
      REGISTER:<port>     — control channel (AUTHORITY / MIRROR / DROP / POS / TICK)
      REGISTER_DB:<port>  — DB channel (DB: requests only, replies sent back inline)
    """
    print(f"GameServer connected from {addr}")
    try:
        # Peek at the first message to decide channel type
        buffer = ""
        while "\n" not in buffer:
            chunk = conn.recv(1024)
            if not chunk:
                return
            buffer += chunk.decode()

        first_msg, buffer = buffer.split("\n", 1)
        first_msg = first_msg.strip()

        if first_msg.startswith("REGISTER_DB:"):
            # ── DB-only channel ───────────────────────────────────────────────
            port = int(first_msg.split(":")[1])
            print(f"[LB] DB channel registered for server {port}")
            # Reuse any remaining buffer data then keep reading DB requests
            while True:
                while "\n" in buffer:
                    msg, buffer = buffer.split("\n", 1)
                    msg = msg.strip()
                    if msg.startswith("DB:"):
                        handle_db_request(msg, conn)
                data = conn.recv(4096)
                if not data:
                    break
                buffer += data.decode()

        else:
            # ── Control channel ───────────────────────────────────────────────
            process_message(first_msg, conn)
            while True:
                while "\n" in buffer:
                    msg, buffer = buffer.split("\n", 1)
                    msg = msg.strip()
                    if not msg:
                        continue
                    process_message(msg, conn)
                data = conn.recv(4096)
                if not data:
                    break
                buffer += data.decode()

    except Exception as e:
        print("Server disconnected", e)
    finally:
        for p, s in list(connected_servers.items()):
            if s == conn:
                del connected_servers[p]
                print(f"Removed server {p}")
        conn.close()


def handle_player_position(pid, x, y, reporting_port):
    overlap_ports = []
    core_port = None

    for port, region in server_regions.items():
        if port not in connected_servers:
            continue

        x1, x2, y1, y2 = region

        overlap_x1 = x1 - OVERLAP_SIZE
        overlap_x2 = x2 + OVERLAP_SIZE
        overlap_y1 = y1 - OVERLAP_SIZE
        overlap_y2 = y2 + OVERLAP_SIZE

        inside_overlap = (
                overlap_x1 <= x <= overlap_x2 and
                overlap_y1 <= y <= overlap_y2
        )

        inside_core = (
                x1 <= x <= x2 and
                y1 <= y <= y2
        )

        if inside_overlap and not inside_core:
            overlap_ports.append(port)

        if inside_core:
            core_port = port

    # ── AUTHORITY ─────────────────────────────────────────────────────────────
    if core_port is not None:
        if player_primary.get(pid) != core_port:
            if reporting_port != core_port:
                current_time = time.time()
                last_authority = player_authority_cooldown.get(pid, 0)

                if current_time - last_authority >= AUTHORITY_COOLDOWN:
                    if pid in player_mirror and player_mirror[pid] == core_port:
                        send_drop_to_server(pid, core_port)
                        del player_mirror[pid]
                        if pid in player_mirror_exit_ticks:
                            del player_mirror_exit_ticks[pid]

                    send_authority(pid, core_port, reporting_port)
                    player_authority_cooldown[pid] = current_time
                    print(f"[LB] Player {pid}: {reporting_port} → {core_port}")

                    player_primary[pid] = core_port
            else:
                player_primary[pid] = core_port
    # ──────────────────────────────────────────────────────────────────────────

    # ── MIRROR ────────────────────────────────────────────────────────────────
    if overlap_ports:
        mirror_port = overlap_ports[0]
        if player_mirror.get(pid) != mirror_port:
            player_mirror[pid] = mirror_port
            send_mirror(pid, mirror_port)
            player_mirror_exit_ticks[pid] = 0
    else:
        if pid in player_mirror:
            player_mirror_exit_ticks[pid] = player_mirror_exit_ticks.get(pid, 0) + 1
            if player_mirror_exit_ticks[pid] >= 5:
                mirror_port = player_mirror[pid]
                send_drop_to_server(pid, mirror_port)
                del player_mirror[pid]
                del player_mirror_exit_ticks[pid]
    # ──────────────────────────────────────────────────────────────────────────


def send_drop(pid, port):
    primary_port = player_primary.get(pid)
    if primary_port and primary_port in connected_servers:
        msg = f"DROP:{pid}\n"
        connected_servers[primary_port].send(msg.encode())


def send_drop_to_server(pid, target_port):
    if target_port in connected_servers:
        msg = f"DROP:{pid}\n"
        connected_servers[target_port].send(msg.encode())


def send_authority(pid, new_port, from_port):
    if from_port in connected_servers:
        msg = f"AUTHORITY:{pid}:{new_port}\n"
        connected_servers[from_port].send(msg.encode())


def send_mirror(pid, mirror_port):
    primary_port = player_primary.get(pid)
    if primary_port and primary_port in connected_servers:
        msg = f"MIRROR:{pid}:{mirror_port}\n"
        connected_servers[primary_port].send(msg.encode())


def start_load_balancer():
    create_db()
    server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    server.bind(("0.0.0.0", 9001))
    server.listen()

    print("Load Balancer started on port 9001 (DB centralised)")

    while True:
        conn, addr = server.accept()
        threading.Thread(target=handle_server, args=(conn, addr), daemon=True).start()


def rebuild_regions():
    server_regions[9999] = [0, vertical_split, 0, horizontal_split]
    server_regions[9998] = [vertical_split, MAP_WIDTH, 0, horizontal_split]
    server_regions[9997] = [0, vertical_split, horizontal_split, MAP_HEIGHT]
    server_regions[9996] = [vertical_split, MAP_WIDTH, horizontal_split, MAP_HEIGHT]


def adjust_regions():
    global vertical_split, horizontal_split
    global last_resize_time

    if time.time() - last_resize_time < RESIZE_COOLDOWN:
        return

    if len(connected_servers) < 4 or len(server_load) < len(connected_servers):
        return

    overloaded = max(server_load, key=server_load.get)
    load_value = server_load[overloaded]

    if load_value < 80:
        return

    if overloaded in (9999, 9997):
        vertical_split = min(vertical_split + SCREEN_SIZE, MAP_WIDTH - SCREEN_SIZE)
    elif overloaded in (9998, 9996):
        vertical_split = max(vertical_split - SCREEN_SIZE, SCREEN_SIZE)

    if overloaded in (9999, 9998):
        horizontal_split = min(horizontal_split + SCREEN_SIZE, MAP_HEIGHT - SCREEN_SIZE)
    elif overloaded in (9997, 9996):
        horizontal_split = max(horizontal_split - SCREEN_SIZE, SCREEN_SIZE)

    rebuild_regions()

    print("Resized grid:")
    print("Vertical split:", vertical_split)
    print("Horizontal split:", horizontal_split)

    last_resize_time = time.time()


def process_message(msg, conn):
    if msg.startswith("REGISTER"):
        port = int(msg.split(":")[1])
        connected_servers[port] = conn
        print(f"Registered GameServer on port {port}")

    elif msg.startswith("TICK"):
        parts = msg.split(":")
        port = int(parts[1])
        tick_ms = int(parts[2])
        server_load[port] = tick_ms
        adjust_regions()

    elif msg.startswith("POS"):
        parts = msg.split(":")
        reporting_port = int(parts[1])
        pid = int(parts[2])
        x = int(parts[3])
        y = int(parts[4])
        handle_player_position(pid, x, y, reporting_port)


if __name__ == "__main__":
    start_load_balancer()