CREATE TABLE IF NOT EXISTS players (
    id INTEGER PRIMARY KEY AUTOINCREMENT,  -- unique player ID
    username REAL NOT NULL,
    password REAL NOT NULL,
    x REAL NOT NULL,                       -- position X
    y REAL NOT NULL                       -- position Y
);
