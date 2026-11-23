"""simula el dispositivo del votante, arma, cifra y firma la papeleta

qué hace: crea una celda paillier por candidato, calcula el hash canónico y firma con la clave rsa del votante
matemática: celda j = Enc(1) si es el elegido y Enc(0) si no, cada una con su propio r aleatorio
cómo se prueba: tests/test_core_flow.py y tests/test_attacks.py arman papeletas con esta clase
qué decir en la defensa: en un sistema real esta clase correría en el teléfono del votante, aquí la simula el servidor
"""
from evote.config import restrict_permissions
from evote.core.ledger import ballot_hash
from evote.core.serialization import (
    canonical_ballot_bytes,
    cells_to_hex,
    paillier_public_from_n_hex,
    rsa_private_from_json,
    rsa_private_to_json,
)
from evote.crypto import paillier, rsa


def _ruta_clave_votante(config, username):
    """ruta del archivo con la clave rsa privada del votante"""
    return config.voters_dir / ("%s_rsa.json" % username)


def create_voter_keys(config, username):
    """genera el par rsa del votante, guarda la privada con permisos 600 y devuelve la pública"""
    pk, sk = rsa.keygen(config.rsa_bits)
    config.voters_dir.mkdir(parents=True, exist_ok=True)
    ruta = _ruta_clave_votante(config, username)
    ruta.write_text(rsa_private_to_json(sk))
    restrict_permissions(ruta)
    return pk


def _truncar(texto, largo=24):
    """acorta un hexadecimal largo para mostrarlo en el inspector"""
    return texto if len(texto) <= largo else texto[:largo] + "…"


class VoterDevice:
    """dispositivo del votante, carga su clave privada y arma papeletas firmadas"""

    def __init__(self, username, config):
        """lee la clave rsa privada del votante desde data/keys/voters"""
        self.username = username
        self.sk = rsa_private_from_json(_ruta_clave_votante(config, username).read_text())

    def build_cells(self, pk, num_candidates, choice_index):
        """una celda por candidato, Enc(1) en el elegido y Enc(0) en el resto
        cada celda usa su propio r para que no se pueda comparar una con otra"""
        if not 0 <= choice_index < num_candidates:
            raise ValueError("candidato fuera de rango")
        vector, celdas, aleatorios = [], [], []
        for j in range(num_candidates):
            m = 1 if j == choice_index else 0
            r = paillier.aleatorio_coprimo(pk.n)
            vector.append(m)
            aleatorios.append(r)
            celdas.append(paillier.encrypt(pk, m, r=r))
        return vector, celdas, aleatorios

    def cast(self, election, choice_index):
        """arma la papeleta y la firma, devuelve el payload para la urna y un trace para el inspector
        el trace solo se muestra una vez y nunca se guarda"""
        pk = paillier_public_from_n_hex(election.paillier_n_hex)
        vector, celdas, aleatorios = self.build_cells(pk, len(election.candidates), choice_index)
        # la firma cubre exactamente los bytes que la urna va a hashear
        mensaje = canonical_ballot_bytes(election.id, celdas)
        firma = rsa.sign(self.sk, mensaje)
        payload = {"cells": cells_to_hex(celdas), "signature": firma.hex()}
        trace = {
            "vector": vector,
            "r": [_truncar(format(r, "x")) for r in aleatorios],
            "cells": payload["cells"],
            "hash": ballot_hash(election.id, celdas),
            "signature": payload["signature"],
        }
        return payload, trace
