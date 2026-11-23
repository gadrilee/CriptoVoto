"""firma rsa con sha-256 y relleno pkcs#1 v1.5, con crt en la firma

qué hace: genera claves rsa, firma mensajes y verifica firmas
matemática: s = em^d mod n, verificación em = s^e mod n, crt combina cálculos módulo p y módulo q
cómo se prueba: tests/test_rsa.py con firmas válidas, un bit alterado, otra clave y crt contra d directo
qué decir en la defensa: el relleno emsa-pkcs1-v1_5 evita el rsa de libro, que es maleable y falsificable
"""
from dataclasses import dataclass

from evote.crypto.math_utils import gcd, i2osp, lcm, mod_inverse, mod_pow, os2ip
from evote.crypto.hmac_kdf import constant_time_equal
from evote.crypto.primes import generate_prime
from evote.crypto.sha256 import sha256

# prefijo digestinfo de sha-256 según rfc 8017, identifica el algoritmo dentro del relleno
PREFIJO_SHA256 = bytes.fromhex("3031300d060960864801650304020105000420")


@dataclass(frozen=True)
class PublicKey:
    """clave pública rsa con n y e"""

    n: int
    e: int


@dataclass(frozen=True)
class PrivateKey:
    """clave privada rsa con d y los datos para crt"""

    n: int
    e: int
    d: int
    p: int
    q: int
    dp: int
    dq: int
    qinv: int


def keygen(bits=1024, e=65537):
    """genera un par rsa de unos bits bits
    exige que e sea coprimo con p-1 y q-1 y calcula los valores de crt"""
    while True:
        p = generate_prime(bits // 2)
        q = generate_prime(bits // 2)
        if p == q:
            continue
        # e debe tener inverso módulo p-1 y módulo q-1
        if gcd(e, p - 1) != 1 or gcd(e, q - 1) != 1:
            continue
        d = mod_inverse(e, lcm(p - 1, q - 1))
        # dp y dq son d reducido, qinv sirve para recombinar con crt
        dp, dq, qinv = d % (p - 1), d % (q - 1), mod_inverse(q, p)
        n = p * q
        return PublicKey(n, e), PrivateKey(n, e, d, p, q, dp, dq, qinv)


def _largo_en_bytes(n):
    """largo k del módulo en bytes"""
    return (n.bit_length() + 7) // 8


def _emsa_pkcs1_v15(mensaje, k):
    """arma em = 00 01 ff...ff 00 digestinfo hash con largo k
    el bloque de ff garantiza que el número sea grande y de formato fijo"""
    digestinfo = PREFIJO_SHA256 + sha256(mensaje)
    largo_relleno = k - len(digestinfo) - 3
    if largo_relleno < 8:
        raise ValueError("el módulo es demasiado corto para sha-256")
    return b"\x00\x01" + b"\xff" * largo_relleno + b"\x00" + digestinfo


def _potencia_privada_directa(sk, m):
    """calcula m^d mod n sin crt, solo sirve de referencia en tests"""
    return mod_pow(m, sk.d, sk.n)


def _potencia_privada_crt(sk, m):
    """calcula m^d mod n con crt, cuatro veces más rápido
    resuelve módulo p y módulo q por separado y recombina"""
    # resultados parciales con exponentes pequeños
    m1 = mod_pow(m % sk.p, sk.dp, sk.p)
    m2 = mod_pow(m % sk.q, sk.dq, sk.q)
    # fórmula de garner para unir ambos residuos
    h = sk.qinv * (m1 - m2) % sk.p
    return m2 + h * sk.q


def sign(sk, message, usar_crt=True):
    """firma un mensaje en bytes, devuelve la firma de k bytes
    calcula sha-256, aplica el relleno y eleva a d"""
    k = _largo_en_bytes(sk.n)
    em = _emsa_pkcs1_v15(message, k)
    m = os2ip(em)
    if usar_crt:
        s = _potencia_privada_crt(sk, m)
    else:
        s = _potencia_privada_directa(sk, m)
    return i2osp(s, k)


def verify(pk, message, signature):
    """verifica una firma, devuelve False ante cualquier problema y nunca lanza
    recupera em con s^e y lo compara con el relleno esperado"""
    k = _largo_en_bytes(pk.n)
    if len(signature) != k:
        return False
    s = os2ip(signature)
    if s >= pk.n:
        return False
    try:
        esperado = _emsa_pkcs1_v15(message, k)
    except ValueError:
        return False
    recuperado = i2osp(mod_pow(s, pk.e, pk.n), k)
    # comparación sin cortocircuito para no filtrar tiempos
    return constant_time_equal(recuperado, esperado)
