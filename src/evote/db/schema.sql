-- esquema de la base de datos del sistema evote
-- solo repository.py ejecuta sql sobre estas tablas

CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    username TEXT NOT NULL UNIQUE,
    role TEXT NOT NULL CHECK (role IN ('votante', 'autoridad')),
    pw_salt TEXT NOT NULL,
    pw_hash TEXT NOT NULL,
    pw_iterations INTEGER NOT NULL,
    rsa_n_hex TEXT NOT NULL,
    rsa_e INTEGER NOT NULL,
    failed_attempts INTEGER NOT NULL DEFAULT 0,
    locked_until INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS elections (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    state TEXT NOT NULL CHECK (state IN ('CONFIGURADA', 'ABIERTA', 'CERRADA', 'ESCRUTADA')),
    paillier_n_hex TEXT NOT NULL,
    key_bits INTEGER NOT NULL,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS candidates (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    election_id INTEGER NOT NULL REFERENCES elections (id),
    name TEXT NOT NULL,
    position INTEGER NOT NULL,
    photo_path TEXT NOT NULL DEFAULT ''
);

CREATE TABLE IF NOT EXISTS ballots (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    election_id INTEGER NOT NULL REFERENCES elections (id),
    user_id INTEGER NOT NULL REFERENCES users (id),
    seq INTEGER NOT NULL,
    cells_json TEXT NOT NULL,
    signature_hex TEXT NOT NULL,
    ballot_hash TEXT NOT NULL,
    chain_hash TEXT NOT NULL,
    UNIQUE (election_id, user_id)
);

CREATE TABLE IF NOT EXISTS tallies (
    election_id INTEGER PRIMARY KEY REFERENCES elections (id),
    products_json TEXT NOT NULL,
    totals_json TEXT NOT NULL,
    consistent INTEGER NOT NULL,
    created_at TEXT NOT NULL
);
