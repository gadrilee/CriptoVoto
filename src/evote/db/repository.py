"""única capa que ejecuta sql

qué hace: crea las tablas y ofrece métodos para guardar y leer usuarios, elecciones, papeletas y escrutinios
matemática: ninguna, los enteros grandes se guardan como texto hexadecimal o json
cómo se prueba: tests/test_core_flow.py y tests/test_attacks.py pasan por aquí en cada operación
qué decir en la defensa: el resto del sistema nunca escribe sql, y las claves foráneas están activadas
"""
import json
import sqlite3
from contextlib import contextmanager
from pathlib import Path

from evote.core.models import Ballot, Candidate, Election, TallyResult, User

RUTA_ESQUEMA = Path(__file__).with_name("schema.sql")


class Repository:
    """envuelve una conexión sqlite y expone operaciones con nombre"""

    def __init__(self, db_path, crear_tablas=True):
        """abre la conexión, activa claves foráneas y crea las tablas si faltan"""
        if str(db_path) != ":memory:":
            Path(db_path).parent.mkdir(parents=True, exist_ok=True)
        # isolation_level None deja el control de transacciones en nuestras manos
        self.conn = sqlite3.connect(str(db_path), isolation_level=None, check_same_thread=False)
        self.conn.row_factory = sqlite3.Row
        self.conn.execute("PRAGMA foreign_keys = ON")
        if crear_tablas:
            self.conn.executescript(RUTA_ESQUEMA.read_text(encoding="utf-8"))
            self._asegurar_columna_foto()

    def _asegurar_columna_foto(self):
        """agrega photo_path en bases creadas antes de soportar fotos"""
        columnas = {fila["name"] for fila in self.conn.execute("PRAGMA table_info(candidates)")}
        if "photo_path" not in columnas:
            self.conn.execute("ALTER TABLE candidates ADD COLUMN photo_path TEXT NOT NULL DEFAULT ''")

    def close(self):
        """cierra la conexión"""
        self.conn.close()

    @contextmanager
    def transaction(self):
        """bloque atómico, confirma al salir bien y deshace si hay una excepción"""
        self.conn.execute("BEGIN IMMEDIATE")
        try:
            yield
        except BaseException:
            self.conn.execute("ROLLBACK")
            raise
        self.conn.execute("COMMIT")

    # usuarios

    def create_user(self, username, role, pw_salt, pw_hash, pw_iterations, rsa_n_hex, rsa_e):
        """inserta un usuario y devuelve su id"""
        cur = self.conn.execute(
            "INSERT INTO users (username, role, pw_salt, pw_hash, pw_iterations, rsa_n_hex, rsa_e) "
            "VALUES (?, ?, ?, ?, ?, ?, ?)",
            (username, role, pw_salt, pw_hash, pw_iterations, rsa_n_hex, rsa_e),
        )
        return cur.lastrowid

    @staticmethod
    def _user(fila):
        """convierte una fila en User o devuelve None"""
        return User(**dict(fila)) if fila else None

    def get_user_by_username(self, username):
        """busca un usuario por nombre"""
        fila = self.conn.execute("SELECT * FROM users WHERE username = ?", (username,)).fetchone()
        return self._user(fila)

    def get_user(self, user_id):
        """busca un usuario por id"""
        fila = self.conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
        return self._user(fila)

    def list_users(self, role=None):
        """lista usuarios, opcionalmente solo de un rol"""
        if role:
            filas = self.conn.execute("SELECT * FROM users WHERE role = ? ORDER BY id", (role,))
        else:
            filas = self.conn.execute("SELECT * FROM users ORDER BY id")
        return [User(**dict(f)) for f in filas]

    def set_login_state(self, user_id, failed_attempts, locked_until):
        """guarda el contador de intentos fallidos y el instante de desbloqueo"""
        self.conn.execute(
            "UPDATE users SET failed_attempts = ?, locked_until = ? WHERE id = ?",
            (failed_attempts, locked_until, user_id),
        )

    # elecciones

    def create_election(self, name, state, paillier_n_hex, key_bits, created_at):
        """inserta una elección y devuelve su id"""
        cur = self.conn.execute(
            "INSERT INTO elections (name, state, paillier_n_hex, key_bits, created_at) VALUES (?, ?, ?, ?, ?)",
            (name, state, paillier_n_hex, key_bits, created_at),
        )
        return cur.lastrowid

    def add_candidate(self, election_id, name, position, photo_path=""):
        """agrega un candidato en una posición"""
        self.conn.execute(
            "INSERT INTO candidates (election_id, name, position, photo_path) VALUES (?, ?, ?, ?)",
            (election_id, name, position, photo_path),
        )

    def get_candidate(self, candidate_id):
        """busca un candidato por id"""
        fila = self.conn.execute("SELECT * FROM candidates WHERE id = ?", (candidate_id,)).fetchone()
        return Candidate(**dict(fila)) if fila else None

    def list_candidates(self, election_id):
        """candidatos ordenados por posición"""
        filas = self.conn.execute(
            "SELECT * FROM candidates WHERE election_id = ? ORDER BY position", (election_id,)
        )
        return [Candidate(**dict(f)) for f in filas]

    def _election(self, fila):
        """convierte una fila en Election con sus candidatos"""
        if not fila:
            return None
        eleccion = Election(**dict(fila))
        eleccion.candidates = self.list_candidates(eleccion.id)
        return eleccion

    def get_election(self, election_id):
        """busca una elección por id"""
        fila = self.conn.execute("SELECT * FROM elections WHERE id = ?", (election_id,)).fetchone()
        return self._election(fila)

    def latest_election(self):
        """la elección más reciente o None"""
        fila = self.conn.execute("SELECT * FROM elections ORDER BY id DESC LIMIT 1").fetchone()
        return self._election(fila)

    def set_election_state(self, election_id, state):
        """cambia el estado de una elección"""
        self.conn.execute("UPDATE elections SET state = ? WHERE id = ?", (state, election_id))

    # papeletas

    def insert_ballot(self, election_id, user_id, seq, cells_hex, signature_hex, ballot_hash, chain_hash):
        """inserta una papeleta, la restricción única impide votar dos veces"""
        self.conn.execute(
            "INSERT INTO ballots (election_id, user_id, seq, cells_json, signature_hex, ballot_hash, chain_hash) "
            "VALUES (?, ?, ?, ?, ?, ?, ?)",
            (election_id, user_id, seq, json.dumps(cells_hex), signature_hex, ballot_hash, chain_hash),
        )

    @staticmethod
    def _ballot(fila):
        """convierte una fila en Ballot, las celdas se leen de hexadecimal a entero"""
        datos = dict(fila)
        datos["cells"] = [int(c, 16) for c in json.loads(datos.pop("cells_json"))]
        return Ballot(**datos)

    def list_ballots(self, election_id):
        """todas las papeletas de una elección en orden de llegada"""
        filas = self.conn.execute(
            "SELECT * FROM ballots WHERE election_id = ? ORDER BY seq", (election_id,)
        )
        return [self._ballot(f) for f in filas]

    def count_ballots(self, election_id):
        """cantidad de papeletas recibidas"""
        fila = self.conn.execute(
            "SELECT COUNT(*) AS total FROM ballots WHERE election_id = ?", (election_id,)
        ).fetchone()
        return fila["total"]

    def has_voted(self, election_id, user_id):
        """verdadero si el usuario ya tiene papeleta en esa elección"""
        fila = self.conn.execute(
            "SELECT 1 FROM ballots WHERE election_id = ? AND user_id = ?", (election_id, user_id)
        ).fetchone()
        return fila is not None

    def last_ballot(self, election_id):
        """la última papeleta de la cadena o None"""
        fila = self.conn.execute(
            "SELECT * FROM ballots WHERE election_id = ? ORDER BY seq DESC LIMIT 1", (election_id,)
        ).fetchone()
        return self._ballot(fila) if fila else None

    def get_ballot_by_hash(self, election_id, ballot_hash):
        """busca una papeleta por su recibo"""
        fila = self.conn.execute(
            "SELECT * FROM ballots WHERE election_id = ? AND ballot_hash = ?", (election_id, ballot_hash)
        ).fetchone()
        return self._ballot(fila) if fila else None

    def get_ballot_of_user(self, election_id, user_id):
        """la papeleta de un usuario o None"""
        fila = self.conn.execute(
            "SELECT * FROM ballots WHERE election_id = ? AND user_id = ?", (election_id, user_id)
        ).fetchone()
        return self._ballot(fila) if fila else None

    # escrutinio

    def save_tally(self, election_id, products, totals, consistent, created_at):
        """guarda productos cifrados, totales y consistencia"""
        self.conn.execute(
            "INSERT OR REPLACE INTO tallies (election_id, products_json, totals_json, consistent, created_at) "
            "VALUES (?, ?, ?, ?, ?)",
            (election_id, json.dumps([format(p, "x") for p in products]), json.dumps(totals),
             1 if consistent else 0, created_at),
        )

    def get_tally(self, election_id):
        """el escrutinio de una elección o None"""
        fila = self.conn.execute("SELECT * FROM tallies WHERE election_id = ?", (election_id,)).fetchone()
        if not fila:
            return None
        return TallyResult(
            election_id=fila["election_id"],
            products=[int(p, 16) for p in json.loads(fila["products_json"])],
            totals=json.loads(fila["totals_json"]),
            consistent=bool(fila["consistent"]),
            created_at=fila["created_at"],
        )

    # utilidades de prueba y mantenimiento

    def execute_raw(self, sql, params=()):
        """ejecuta sql arbitrario, solo lo usan los tests de ataques para corromper datos a propósito"""
        return self.conn.execute(sql, params)
