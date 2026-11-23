"""urna electrónica, valida y guarda papeletas cifradas

qué hace: comprueba estado, celdas, firma y doble voto, y encadena la papeleta en el ledger
matemática: verifica la firma rsa del votante y que cada celda sea un cifrado válido módulo n^2
cómo se prueba: tests/test_attacks.py intenta cada una de las trampas y espera un rechazo
qué decir en la defensa: la urna nunca ve el voto en claro, pero sí sabe quién envió cada papeleta cifrada
"""
import sqlite3

from evote.core import ledger
from evote.core.models import ABIERTA, ROL_VOTANTE
from evote.core.serialization import (
    canonical_ballot_bytes,
    cells_from_hex,
    paillier_public_from_n_hex,
    rsa_public_from_hex,
)
from evote.crypto import paillier, rsa


class BallotError(Exception):
    """papeleta rechazada, el mensaje explica el motivo"""


def _leer_payload(payload):
    """extrae celdas y firma del payload, rechaza formatos raros"""
    try:
        celdas = cells_from_hex(payload["cells"])
        firma = bytes.fromhex(payload["signature"])
    except (KeyError, TypeError, ValueError, AttributeError):
        raise BallotError("papeleta mal formada")
    return celdas, firma


def _validar_celdas(pk, celdas, num_candidatos):
    """la cantidad de celdas debe igualar a los candidatos y cada una debe ser un cifrado válido"""
    if len(celdas) != num_candidatos:
        raise BallotError("cantidad de celdas incorrecta")
    for celda in celdas:
        if not paillier.validate_ciphertext(pk, celda):
            raise BallotError("una celda no es un cifrado válido")


def _validar_firma(user, election_id, celdas, firma):
    """la firma debe verificar con la clave pública rsa del usuario autenticado"""
    pk_rsa = rsa_public_from_hex(user.rsa_n_hex, user.rsa_e)
    if not rsa.verify(pk_rsa, canonical_ballot_bytes(election_id, celdas), firma):
        raise BallotError("firma inválida")


def submit(repo, user, election_id, payload):
    """valida en orden, estado, celdas, firma y doble voto, y luego guarda todo en una transacción
    devuelve el recibo con el hash de la papeleta, su posición y el eslabón de la cadena"""
    if user.role != ROL_VOTANTE:
        raise BallotError("solo los votantes pueden votar")
    eleccion = repo.get_election(election_id)
    if eleccion is None:
        raise BallotError("la elección no existe")
    # 1 la elección debe estar abierta
    if eleccion.state != ABIERTA:
        raise BallotError("la elección no está abierta")
    celdas, firma = _leer_payload(payload)
    pk = paillier_public_from_n_hex(eleccion.paillier_n_hex)
    # 2 y 3 cantidad de celdas y validez de cada una
    _validar_celdas(pk, celdas, len(eleccion.candidates))
    # 4 firma del votante autenticado
    _validar_firma(user, election_id, celdas, firma)
    return _guardar(repo, eleccion, user, celdas, firma)


def _guardar(repo, eleccion, user, celdas, firma):
    """pasos 5 a 7, doble voto, inserción y cadena, todo dentro de una sola transacción"""
    try:
        with repo.transaction():
            # 5 un usuario solo vota una vez
            if repo.has_voted(eleccion.id, user.id):
                raise BallotError("este usuario ya votó")
            ultima = repo.last_ballot(eleccion.id)
            previo = ultima.chain_hash if ultima else ledger.genesis_hash(eleccion.id, eleccion.paillier_n_hex)
            seq = (ultima.seq if ultima else 0) + 1
            # 7 hash de la papeleta y eslabón nuevo de la cadena
            hash_papeleta = ledger.ballot_hash(eleccion.id, celdas)
            eslabon = ledger.next_chain_hash(previo, hash_papeleta)
            # 6 papeleta y registro de voto se guardan juntos
            repo.insert_ballot(
                eleccion.id, user.id, seq, [format(c, "x") for c in celdas], firma.hex(), hash_papeleta, eslabon
            )
    except sqlite3.IntegrityError:
        raise BallotError("este usuario ya votó")
    return {"ballot_hash": hash_papeleta, "seq": seq, "chain_hash": eslabon}
