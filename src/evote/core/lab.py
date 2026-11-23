"""laboratorio didáctico, claves demo de 256 bits y operaciones paso a paso

qué hace: cifra dos números y muestra que el producto descifra a la suma, y firma un mensaje alterando un bit
matemática: Dec(Enc(a) * Enc(b)) = a + b y verify falla si cambia un bit del mensaje
cómo se prueba: tests/test_web.py llama a las rutas del laboratorio
qué decir en la defensa: las claves del laboratorio se generan al arrancar y nunca son las de la elección real
"""
from dataclasses import dataclass

from evote.crypto import paillier, rsa

LIMITE_NUMERO = 10 ** 9
LIMITE_MENSAJE = 200


@dataclass
class LabKeys:
    """claves efímeras del laboratorio"""

    paillier_pk: paillier.PublicKey
    paillier_sk: paillier.PrivateKey
    rsa_pk: rsa.PublicKey
    rsa_sk: rsa.PrivateKey


def create_lab_keys():
    """genera paillier de 256 bits y rsa de 512 bits, suficientes para enseñar y rápidos de crear"""
    pk_p, sk_p = paillier.keygen(256)
    pk_r, sk_r = rsa.keygen(512)
    return LabKeys(pk_p, sk_p, pk_r, sk_r)


def _entero_valido(valor):
    """convierte a entero y exige 0 <= valor < límite"""
    numero = int(valor)
    if not 0 <= numero < LIMITE_NUMERO:
        raise ValueError("los números deben estar entre 0 y %d" % (LIMITE_NUMERO - 1))
    return numero


def paillier_demo(keys, a, b):
    """cifra a y b, multiplica los cifrados, descifra el producto y lo compara con a + b"""
    a, b = _entero_valido(a), _entero_valido(b)
    pk, sk = keys.paillier_pk, keys.paillier_sk
    ca, cb = paillier.encrypt(pk, a), paillier.encrypt(pk, b)
    producto = paillier.add(pk, ca, cb)
    descifrado = paillier.decrypt(sk, producto)
    return {
        "a": a, "b": b,
        "n": format(pk.n, "x"),
        "cifrado_a": format(ca, "x"),
        "cifrado_b": format(cb, "x"),
        "producto": format(producto, "x"),
        "descifrado": descifrado,
        "suma": a + b,
        "coincide": descifrado == a + b,
    }


def rsa_demo(keys, mensaje, bit):
    """firma el mensaje, verifica el original y verifica una copia con un bit volteado
    el bit se cuenta desde el primer byte del mensaje"""
    datos = str(mensaje).encode("utf-8")
    if not 1 <= len(datos) <= LIMITE_MENSAJE:
        raise ValueError("el mensaje debe tener entre 1 y %d bytes" % LIMITE_MENSAJE)
    bit = int(bit) % (len(datos) * 8)
    firma = rsa.sign(keys.rsa_sk, datos)
    alterado = bytearray(datos)
    # se voltea un solo bit del mensaje con xor
    alterado[bit // 8] ^= 1 << (bit % 8)
    return {
        "mensaje": datos.decode("utf-8"),
        "firma": firma.hex(),
        "bit": bit,
        "mensaje_alterado_hex": bytes(alterado).hex(),
        "mensaje_original_hex": datos.hex(),
        "verifica_original": rsa.verify(keys.rsa_pk, datos, firma),
        "verifica_alterado": rsa.verify(keys.rsa_pk, bytes(alterado), firma),
    }
