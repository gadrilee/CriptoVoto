"""pruebas de hmac, pbkdf2 y comparación en tiempo constante

qué hace: verifica los vectores de rfc 4231 y vectores conocidos de pbkdf2 y compara contra hmac y hashlib
matemática: ninguna nueva, solo comprobación de resultados
cómo se prueba: vectores oficiales más validación cruzada con la librería estándar
qué decir en la defensa: una clave de más de 64 bytes se hashea primero, por eso se prueba con claves largas
"""
import hashlib
import hmac
import os

from evote.crypto.hmac_kdf import constant_time_equal, hmac_sha256, pbkdf2_hmac_sha256


def test_hmac_rfc4231_caso_1():
    """clave de 20 bytes 0x0b y dato hi there"""
    clave = b"\x0b" * 20
    esperado = "b0344c61d8db38535ca8afceaf0bf12b881dc200c9833da726e9376c2e32cff7"
    assert hmac_sha256(clave, b"Hi There").hex() == esperado


def test_hmac_rfc4231_caso_2():
    """clave jefe"""
    esperado = "5bdcc146bf60754e6a042426089575c75a003f089d2739839dec58b964ec3843"
    assert hmac_sha256(b"Jefe", b"what do ya want for nothing?").hex() == esperado


def test_hmac_rfc4231_clave_larga():
    """caso 6, clave de 131 bytes 0xaa, se hashea antes de usarse"""
    clave = b"\xaa" * 131
    dato = b"Test Using Larger Than Block-Size Key - Hash Key First"
    esperado = "60e431591ee0b67f0d8a26aacbf5b77f8e0bc6213728c5140546040f0ee37f54"
    assert hmac_sha256(clave, dato).hex() == esperado


def test_hmac_cruzado_con_libreria():
    """claves de varios largos contra la librería estándar"""
    for largo in (0, 1, 20, 63, 64, 65, 200):
        clave = os.urandom(largo)
        dato = os.urandom(123)
        assert hmac_sha256(clave, dato) == hmac.new(clave, dato, hashlib.sha256).digest()


def test_pbkdf2_vectores():
    """vectores con 1 y 2 iteraciones"""
    uno = "120fb6cffcf8b32c43e7225256c4f837a86548c92ccc35480805987cb70be17b"
    dos = "ae4d0c95af6b46d32d0adff928f06dd02a303f8ef3c251dfd6e2d85a95474c43"
    assert pbkdf2_hmac_sha256(b"password", b"salt", 1).hex() == uno
    assert pbkdf2_hmac_sha256(b"password", b"salt", 2).hex() == dos


def test_pbkdf2_cruzado_con_libreria():
    """varios largos de salida, incluso más de un bloque"""
    for dklen in (16, 32, 40, 64):
        esperado = hashlib.pbkdf2_hmac("sha256", b"clave", b"sal", 50, dklen)
        assert pbkdf2_hmac_sha256(b"clave", b"sal", 50, dklen) == esperado


def test_constant_time_equal():
    """iguales, distintos y largos diferentes"""
    assert constant_time_equal(b"abc", b"abc")
    assert not constant_time_equal(b"abc", b"abd")
    assert not constant_time_equal(b"abc", b"abcd")
    assert constant_time_equal(b"", b"")
