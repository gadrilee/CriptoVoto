"""cadena de hashes o tablón de transparencia

qué hace: encadena cada papeleta con la anterior y permite verificar que nada fue alterado
matemática: chain_i = sha256(chain_(i-1) || hash_i) con génesis sha256 de EVOTE más el id y n
cómo se prueba: tests/test_attacks.py altera una papeleta guardada y verify_chain la detecta
qué decir en la defensa: cambiar una papeleta cambia su hash y todos los eslabones siguientes, por eso se nota
"""
from dataclasses import dataclass
from typing import Optional

from evote.core.serialization import canonical_ballot_bytes
from evote.crypto.sha256 import sha256


@dataclass
class ChainStatus:
    """resultado de verificar la cadena, ok y la primera posición corrupta si hay"""

    ok: bool
    checked: int
    first_bad_seq: Optional[int] = None
    reason: str = ""


def genesis_hash(election_id, n_hex):
    """eslabón inicial, depende de la elección y de su clave pública"""
    return sha256(b"GENESIS|" + str(election_id).encode() + n_hex.encode()).hex()


def ballot_hash(election_id, cells):
    """hash de la papeleta, es el recibo del votante"""
    return sha256(canonical_ballot_bytes(election_id, cells)).hex()


def next_chain_hash(previous_chain_hex, ballot_hash_hex):
    """eslabón nuevo, sha-256 del eslabón anterior seguido del hash de la papeleta"""
    return sha256(bytes.fromhex(previous_chain_hex) + bytes.fromhex(ballot_hash_hex)).hex()


def verify_chain(repo, election_id):
    """recorre las papeletas en orden y recalcula hash y eslabón de cada una
    devuelve la primera posición donde algo no coincide"""
    eleccion = repo.get_election(election_id)
    previo = genesis_hash(election_id, eleccion.paillier_n_hex)
    revisadas = 0
    for papeleta in repo.list_ballots(election_id):
        # el hash guardado debe coincidir con el hash recalculado desde las celdas
        hash_recalculado = ballot_hash(election_id, papeleta.cells)
        if hash_recalculado != papeleta.ballot_hash:
            return ChainStatus(False, revisadas, papeleta.seq, "el contenido de la papeleta fue alterado")
        # el eslabón guardado debe coincidir con el recalculado desde el anterior
        eslabon = next_chain_hash(previo, hash_recalculado)
        if eslabon != papeleta.chain_hash:
            return ChainStatus(False, revisadas, papeleta.seq, "el eslabón de la cadena no coincide")
        previo = eslabon
        revisadas += 1
    return ChainStatus(True, revisadas)
