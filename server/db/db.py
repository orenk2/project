import sqlite3
from pathlib import Path

def create_db():
    # Connect and create DB
    conn = sqlite3.connect(DB_PATH, timeout=5)
    conn.execute("PRAGMA journal_mode=WAL;")
    conn.row_factory = sqlite3.Row
    with open(SCHEMA_PATH, "r", encoding="utf-8") as f:
        conn.executescript(f.read())
    conn.commit()
    conn.close()
    print("Database created and schema applied!")

def add_player(username, password, x=1700, y=2100):
    conn = sqlite3.connect(DB_PATH, timeout=5)
    cur = conn.cursor()
    cur.execute(
        "INSERT INTO players (username, password, x, y) VALUES (?, ?, ?, ?)",
        (username, password, x, y)
    )

    player_id = cur.lastrowid

    # create empty inventory
    cur.execute("""
        INSERT INTO inventory (player_id, slot1, slot2, slot3, slot4, slot5)
        VALUES (?, 0, 0, 0, 0, 0)
    """, (player_id,))

    conn.commit()
    conn.close()

    return player_id

def change_player_place(player_id,x,y):
    """Update a player's health and/or position"""
    conn = sqlite3.connect(DB_PATH, timeout=5)
    cursor = conn.cursor()

    # Build dynamic query depending on which values are provided
    fields = []
    values = []
    fields.append("x = ?")
    values.append(x)
    fields.append("y = ?")
    values.append(y)

    query = f"UPDATE players SET {', '.join(fields)} WHERE id = ?"
    values.append(player_id)
    cursor.execute(query, values)
    conn.commit()

    conn.close()

def get_player_position(player_id):
    """Retrieve only id, x, and y for a player"""
    conn = sqlite3.connect(DB_PATH)

    cursor = conn.cursor()

    cursor.execute("SELECT x, y FROM players WHERE id = ?", (player_id,))
    result = cursor.fetchone()
    conn.close()
    return result  # returns a tuple like (0.0, 0.0)

def get_player_id(username, password):
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()

    cursor.execute(
        "SELECT id FROM players WHERE username = ? AND password = ?",
        (username, password)
    )

    result = cursor.fetchone()
    conn.close()

    return result

def existing_user(username):
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()

    cursor.execute(
        "SELECT id FROM players WHERE username = ?",
        (username,)
    )

    result = cursor.fetchone()
    conn.close()

    return result

def save_inventory(player_id, items):
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()

    cur.execute("""
        UPDATE inventory
        SET slot1=?, slot2=?, slot3=?, slot4=?, slot5=?
        WHERE player_id=?
    """, (*items, player_id))

    conn.commit()
    conn.close()

def load_inventory(player_id):
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()

    cur.execute("""
        SELECT slot1, slot2, slot3, slot4, slot5
        FROM inventory
        WHERE player_id=?
    """, (player_id,))

    row = cur.fetchone()
    conn.close()

    if row:
        return list(row)

    return [0,0,0,0,0]

# Paths
DB_PATH = Path(__file__).parent / "game.db"
SCHEMA_PATH = Path(__file__).parent / "schema.sql"

# Ensure folder exists
DB_PATH.parent.mkdir(parents=True, exist_ok=True)

