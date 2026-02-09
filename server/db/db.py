import sqlite3
from pathlib import Path

DB_PATH = Path("server/db/game.db")
SCHEMA_PATH = Path("server/db/schema.sql")

# make sure folder exists
DB_PATH.parent.mkdir(parents=True, exist_ok=True)

conn = sqlite3.connect(DB_PATH)
with open(SCHEMA_PATH, "r", encoding="utf-8") as f:
    conn.executescript(f.read())
conn.commit()
conn.close()

print("Database created and schema applied!")