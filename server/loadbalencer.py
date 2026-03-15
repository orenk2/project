import socket
import threading
import time

last_resize_time = 0
RESIZE_COOLDOWN = 5
connected_servers = {}  # port -> socket

# =============================
# ZONE + MIRROR CONFIG
# =============================

SCREEN_SIZE = 800

MAP_WIDTH = 4800 * 16
MAP_HEIGHT = 2700 * 16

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

AUTHORITY_COOLDOWN = 1.0  # Don't send another AUTHORITY for 1 second
MIRROR_DELAY_AFTER_AUTHORITY = 2.0  # Wait 2 seconds after AUTHORITY before creating mirror


def handle_server(conn, addr):
    print(f"GameServer connected from {addr}")
    try:
        buffer = ""
        while True:
            data = conn.recv(1024)
            if not data:
                break
            buffer += data.decode()
            while "\n" in buffer:
                msg, buffer = buffer.split("\n", 1)
                process_message(msg.strip(), conn)
    except Exception as e:
        print("Server disconnected", e)
    finally:
        for p, s in list(connected_servers.items()):
            if s == conn:
                del connected_servers[p]
                print(f"Removed server {p}")
        conn.close()


def handle_player_position(pid, x, y, reporting_port):
    """
    reporting_port: the server port that sent this POS update —
                    i.e. the server the player is currently connected to.
    """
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
            # Only redirect if NOT already on correct server AND cooldown expired
            if reporting_port != core_port:
                current_time = time.time()
                last_authority = player_authority_cooldown.get(pid, 0)

                # Check cooldown to prevent infinite reconnection loops
                if current_time - last_authority >= AUTHORITY_COOLDOWN:
                    # STEP 1: Drop mirror to target server (it's about to become primary!)
                    if pid in player_mirror and player_mirror[pid] == core_port:
                        send_drop_to_server(pid, core_port)  # Use send_drop_to_server, not send_drop!
                        print(f"[LB] Dropped mirror to {core_port} before AUTHORITY (will become primary)")
                        del player_mirror[pid]
                        if pid in player_mirror_exit_ticks:
                            del player_mirror_exit_ticks[pid]

                    # STEP 2: Send AUTHORITY to redirect client
                    send_authority(pid, core_port, reporting_port)
                    player_authority_cooldown[pid] = current_time

                    # STEP 3: Update primary server
                    player_primary[pid] = core_port
                else:
                    # Skip - we just sent AUTHORITY recently
                    print(f"[LB] Skipping AUTHORITY for player {pid} (cooldown active)")
            else:
                # Already on correct server, just update
                player_primary[pid] = core_port
    # ──────────────────────────────────────────────────────────────────────────

    # ── MIRROR ────────────────────────────────────────────────────────────────
    if overlap_ports:
        mirror_port = overlap_ports[0]
        if player_mirror.get(pid) != mirror_port:
            print(f"[LB] Creating MIRROR for player {pid} to port {mirror_port}")
            player_mirror[pid] = mirror_port
            send_mirror(pid, mirror_port)
            # Reset drop counter when entering overlap zone
            player_mirror_exit_ticks[pid] = 0
    else:
        # Only drop mirror after player has been out of overlap for 5 ticks
        # This prevents oscillation at the boundary
        if pid in player_mirror:
            player_mirror_exit_ticks[pid] = player_mirror_exit_ticks.get(pid, 0) + 1
            if player_mirror_exit_ticks[pid] >= 5:
                mirror_port = player_mirror[pid]
                send_drop_to_server(pid, mirror_port)  # Drop on mirror server, not primary!
                print(f"[LB] Dropped mirror on server {mirror_port}")
                del player_mirror[pid]
                del player_mirror_exit_ticks[pid]
    # ──────────────────────────────────────────────────────────────────────────


def send_drop(pid, port):
    primary_port = player_primary.get(pid)
    if primary_port and primary_port in connected_servers:
        msg = f"DROP:{pid}\n"
        print(f"[LB] sending to server {primary_port}: DROP:{pid}")
        connected_servers[primary_port].send(msg.encode())


def send_drop_to_server(pid, target_port):
    """Send DROP command directly to a specific server port"""
    if target_port in connected_servers:
        msg = f"DROP:{pid}\n"
        print(f"[LB] sending DROP to server {target_port} for player {pid}")
        connected_servers[target_port].send(msg.encode())


def send_authority(pid, new_port, from_port):
    """
    Tell the server at from_port to redirect the client (pid) to new_port.
    from_port is where the player currently is connected.
    """
    if from_port in connected_servers:
        msg = f"AUTHORITY:{pid}:{new_port}\n"
        print(f"[LB] sending to server {from_port}: AUTHORITY:{pid}:{new_port}")
        connected_servers[from_port].send(msg.encode())


def send_mirror(pid, mirror_port):
    primary_port = player_primary.get(pid)
    if primary_port and primary_port in connected_servers:
        msg = f"MIRROR:{pid}:{mirror_port}\n"
        print(f"[LB] sending to server {primary_port}: MIRROR:{pid}:{mirror_port}")
        connected_servers[primary_port].send(msg.encode())


def start_load_balancer():
    server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    server.bind(("0.0.0.0", 9001))
    server.listen()

    print("Load Balancer started on port 9001")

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

    if overloaded in (9999, 9997):  # left
        vertical_split = min(vertical_split + SCREEN_SIZE, MAP_WIDTH - SCREEN_SIZE)
    elif overloaded in (9998, 9996):  # right
        vertical_split = max(vertical_split - SCREEN_SIZE, SCREEN_SIZE)

    if overloaded in (9999, 9998):  # top
        horizontal_split = min(horizontal_split + SCREEN_SIZE, MAP_HEIGHT - SCREEN_SIZE)
    elif overloaded in (9997, 9996):  # bottom
        horizontal_split = max(horizontal_split - SCREEN_SIZE, SCREEN_SIZE)

    rebuild_regions()

    print("Resized grid:")
    print("Vertical split:", vertical_split)
    print("Horizontal split:", horizontal_split)

    last_resize_time = time.time()


def process_message(msg, conn):
    print("Received:", msg)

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
        reporting_port = int(parts[1])  # which server sent this POS
        pid = int(parts[2])
        x = int(parts[3])
        y = int(parts[4])
        handle_player_position(pid, x, y, reporting_port)  # pass reporting_port


if __name__ == "__main__":
    start_load_balancer()