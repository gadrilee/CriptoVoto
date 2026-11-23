"""hmac-sha256, pbkdf2 y comparación en tiempo constante

qué hace: autentica mensajes con una clave, deriva claves desde contraseñas y compara sin filtrar tiempos
matemática: hmac = h((k xor opad) || h((k xor ipad) || m)), pbkdf2 aplica hmac repetido y combina con xor
cómo se prueba: tests/test_hmac_kdf.py con rfc 4231, rfc 6070 y validación cruzada contra la librería estándar
qué decir en la defensa: las iteraciones de pbkdf2 encarecen cada intento de adivinar una contraseña
"""
import struct

from evote.crypto.sha256 import sha256

TAMANO_BLOQUE = 64


def hmac_sha256(key, msg):
    """hmac según rfc 2104
    ajusta la clave al tamaño de bloque y hace dos pasadas de sha-256 con ipad y opad"""
    # una clave más larga que el bloque se reemplaza por su resumen
    if len(key) > TAMANO_BLOQUE:
        key = sha256(key)
    # una clave corta se completa con ceros hasta 64 bytes
    key = key + b"\x00" * (TAMANO_BLOQUE - len(key))
    ipad = bytes(b ^ 0x36 for b in key)
    opad = bytes(b ^ 0x5C for b in key)
    # pasada interna sobre el mensaje y pasada externa sobre el resultado
    interno = sha256(ipad + msg)
    return sha256(opad + interno)


def _xor_bytes(a, b):
    """xor byte a byte de dos cadenas del mismo largo"""
    return bytes(x ^ y for x, y in zip(a, b))


def _bloque_pbkdf2(password, salt, iterations, indice):
    """calcula un bloque de 32 bytes de la salida de pbkdf2
    u1 = hmac(sal || indice), cada u siguiente es el hmac del anterior, y el bloque es el xor de todos"""
    u = hmac_sha256(password, salt + struct.pack(">I", indice))
    resultado = u
    for _ in range(iterations - 1):
        # se encadena el hmac anterior y se acumula con xor
        u = hmac_sha256(password, u)
        resultado = _xor_bytes(resultado, u)
    return resultado


def pbkdf2_hmac_sha256(password, salt, iterations, dklen=32):
    """pbkdf2 según rfc 8018 con hmac-sha256 como función pseudoaleatoria
    concatena bloques de 32 bytes hasta cubrir dklen"""
    if iterations < 1 or dklen < 1:
        raise ValueError("iteraciones y largo deben ser positivos")
    bloques = b""
    indice = 1
    while len(bloques) < dklen:
        bloques += _bloque_pbkdf2(password, salt, iterations, indice)
        indice += 1
    return bloques[:dklen]


def constant_time_equal(a, b):
    """compara dos cadenas sin cortocircuito
    acumula las diferencias con or y mira el resultado al final"""
    if len(a) != len(b):
        return False
    diferencia = 0
    for x, y in zip(a, b):
        diferencia |= x ^ y
    return diferencia == 0
