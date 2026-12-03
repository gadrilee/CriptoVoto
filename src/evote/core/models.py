"""modelos de datos de la elección

qué hace: define las dataclasses Election, Candidate, User, Ballot y TallyResult y los estados de la elección
matemática: ninguna, solo estructuras de datos
cómo se prueba: se usan en todos los tests del núcleo y de la web
qué decir en la defensa: la elección avanza solo hacia adelante, configurada, abierta, cerrada y escrutada
"""
from dataclasses import dataclass, field
from typing import List, Optional

# estados posibles de una elección, en orden
CONFIGURADA = "CONFIGURADA"
ABIERTA = "ABIERTA"
CERRADA = "CERRADA"
ESCRUTADA = "ESCRUTADA"
ESTADOS = [CONFIGURADA, ABIERTA, CERRADA, ESCRUTADA]

# roles de usuario
ROL_VOTANTE = "votante"
ROL_AUTORIDAD = "autoridad"


@dataclass
class Candidate:
    """candidato de una elección, position es la columna de su celda en la papeleta"""

    id: int
    election_id: int
    name: str
    position: int
    photo_path: str = ""


@dataclass
class Election:
    """elección con su clave pública paillier y sus candidatos"""

    id: int
    name: str
    state: str
    paillier_n_hex: str
    key_bits: int
    created_at: str
    candidates: List[Candidate] = field(default_factory=list)


@dataclass
class User:
    """usuario del sistema con su hash de contraseña y su clave pública rsa"""

    id: int
    username: str
    role: str
    pw_salt: str
    pw_hash: str
    pw_iterations: int
    rsa_n_hex: str
    rsa_e: int
    failed_attempts: int = 0
    locked_until: int = 0


@dataclass
class Ballot:
    """papeleta cifrada guardada en la urna, una celda por candidato"""

    id: int
    election_id: int
    user_id: int
    seq: int
    cells: List[int]
    signature_hex: str
    ballot_hash: str
    chain_hash: str


@dataclass
class TallyResult:
    """resultado del escrutinio con productos cifrados, totales y consistencia"""

    election_id: int
    products: List[int]
    totals: List[int]
    consistent: bool
    created_at: str
    message: Optional[str] = None
