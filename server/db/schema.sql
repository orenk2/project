CREATE TABLE IF NOT EXISTS players (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    username TEXT NOT NULL,
    password TEXT NOT NULL,
    x INTEGER NOT NULL,
    y INTEGER NOT NULL,
    hp INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS inventory (
    player_id INTEGER PRIMARY KEY,
    slot1 INTEGER,
    slot2 INTEGER,
    slot3 INTEGER,
    slot4 INTEGER,
    slot5 INTEGER,
    FOREIGN KEY(player_id) REFERENCES players(id)
);

CREATE TABLE IF NOT EXISTS monsters (
    monster_id INTEGER PRIMARY KEY,
    x REAL,
    y REAL,
    direction INTEGER,
    speed INTEGER,
    type TEXT,
    last_attack REAL
);