"""pruebas de sha256 con vectores oficiales y validación cruzada

qué hace: compara nuestro sha-256 con los vectores de fips 180-4 y con la librería estándar
matemática: ninguna nueva, solo comprobación de resultados
cómo se prueba: longitudes de 0 a 300 bytes y mensajes largos aleatorios
qué decir en la defensa: si coincide con la librería en cientos de longitudes, el relleno y las rondas están bien
"""
import hashlib
import os

from evote.crypto.sha256 import sha256, sha256_hex


def test_vector_vacio():
    """resumen del mensaje vacío"""
    assert sha256_hex(b"") == "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"


def test_vector_abc():
    """resumen de abc"""
    assert sha256_hex(b"abc") == "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad"


def test_vector_dos_bloques():
    """el mensaje de 56 bytes obliga a usar dos bloques"""
    msg = b"abcdbcdecdefdefgefghfghighijhijkijkljklmklmnlmnomnopnopq"
    assert sha256_hex(msg) == "248d6a61d20638b8e5c026930c3e6039a33ce45964ff2167f6ecedd419db06c1"


def test_millon_de_a():
    """vector oficial de un millón de letras a"""
    esperado = "cdc76e5c9914fb9281a1c7e284d73e67f1809a48a497200e046d39ccc7112cd0"
    assert sha256_hex(b"a" * 1_000_000) == esperado


def test_longitudes_0_a_300():
    """cada longitud prueba un caso distinto de relleno"""
    for largo in range(301):
        data = bytes((i * 7 + 3) % 256 for i in range(largo))
        assert sha256(data) == hashlib.sha256(data).digest(), largo


def test_mensajes_largos_aleatorios():
    """20 mensajes aleatorios de hasta 5000 bytes"""
    for _ in range(20):
        data = os.urandom(int.from_bytes(os.urandom(2), "big") % 5000)
        assert sha256(data) == hashlib.sha256(data).digest()


def test_salida_de_32_bytes():
    """el resumen siempre mide 32 bytes"""
    assert len(sha256(b"cualquier cosa")) == 32
