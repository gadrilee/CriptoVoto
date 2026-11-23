"""conversión de claves y papeletas a json con enteros en hexadecimal

qué hace: guarda y lee claves paillier y rsa y arma los bytes canónicos de una papeleta
matemática: un entero se escribe en hexadecimal sin ceros a la izquierda
cómo se prueba: tests/test_core_flow.py guarda y recarga claves y papeletas
qué decir en la defensa: lo que se hashea y se firma son los bytes canónicos, así firmante y urna ven lo mismo
"""
import json

from evote.crypto import paillier, rsa


def int_to_hex(x):
    """entero a texto hexadecimal"""
    return format(x, "x")


def hex_to_int(texto):
    """texto hexadecimal a entero, error si el texto no es hexadecimal"""
    return int(texto, 16)


def paillier_public_to_dict(pk):
    """clave pública paillier a diccionario"""
    return {"n": int_to_hex(pk.n)}


def paillier_public_from_n_hex(n_hex):
    """reconstruye la clave pública paillier desde n en hexadecimal"""
    return paillier.PublicKey(hex_to_int(n_hex))


def paillier_private_to_json(sk):
    """clave privada paillier a json, solo lam, mu y n, nunca p ni q"""
    return json.dumps({"lam": int_to_hex(sk.lam), "mu": int_to_hex(sk.mu), "n": int_to_hex(sk.n)})


def paillier_private_from_json(texto):
    """json a clave privada paillier"""
    datos = json.loads(texto)
    return paillier.PrivateKey(hex_to_int(datos["lam"]), hex_to_int(datos["mu"]), hex_to_int(datos["n"]))


def rsa_private_to_json(sk):
    """clave privada rsa a json con todos los campos de crt"""
    campos = ["n", "e", "d", "p", "q", "dp", "dq", "qinv"]
    return json.dumps({c: int_to_hex(getattr(sk, c)) for c in campos})


def rsa_private_from_json(texto):
    """json a clave privada rsa"""
    datos = json.loads(texto)
    return rsa.PrivateKey(**{c: hex_to_int(v) for c, v in datos.items()})


def rsa_public_from_hex(n_hex, e):
    """clave pública rsa desde n en hexadecimal y e entero"""
    return rsa.PublicKey(hex_to_int(n_hex), int(e))


def cells_to_hex(cells):
    """lista de enteros a lista de textos hexadecimales"""
    return [int_to_hex(c) for c in cells]


def cells_from_hex(textos):
    """lista de textos hexadecimales a enteros, error si alguno es inválido"""
    return [hex_to_int(t) for t in textos]


def canonical_ballot_bytes(election_id, cells):
    """bytes que se hashean y se firman, EVOTE|id|celda0|celda1|...
    todas las celdas van en hexadecimal minúscula separadas por barra vertical"""
    hex_cells = [int_to_hex(c).encode() for c in cells]
    return b"EVOTE|" + str(election_id).encode() + b"|" + b"|".join(hex_cells)


def payload_to_json(payload):
    """papeleta lista para enviar a texto json"""
    return json.dumps(payload)


def payload_from_json(texto):
    """texto json a papeleta, error si el formato no es válido"""
    datos = json.loads(texto)
    if not isinstance(datos, dict) or "cells" not in datos or "signature" not in datos:
        raise ValueError("papeleta mal formada")
    return datos
