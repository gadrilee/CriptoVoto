"""pruebas de rsa

qué hace: verifica firma y verificación, manipulación de bits, otra clave, crt y el relleno
matemática: s^e mod n debe devolver el bloque em con formato pkcs#1 v1.5
cómo se prueba: claves de 512 bits por velocidad
qué decir en la defensa: cambiar un solo bit del mensaje o de la firma hace fallar la verificación
"""
import hashlib

import pytest

from evote.crypto import rsa
from evote.crypto.math_utils import os2ip


@pytest.fixture(scope="module")
def claves():
    """dos pares rsa de 512 bits para los tests del módulo"""
    return rsa.keygen(512), rsa.keygen(512)


def test_firma_valida_verifica(claves):
    """una firma recién hecha se acepta"""
    (pk, sk), _ = claves
    firma = rsa.sign(sk, b"mensaje de prueba")
    assert len(firma) == 64
    assert rsa.verify(pk, b"mensaje de prueba", firma)


def test_mensaje_alterado_falla(claves):
    """voltear un bit del mensaje invalida la firma"""
    (pk, sk), _ = claves
    firma = rsa.sign(sk, b"voto por candidato 1")
    assert not rsa.verify(pk, b"voto por candidato 2", firma)
    alterado = bytearray(b"voto por candidato 1")
    alterado[0] ^= 1
    assert not rsa.verify(pk, bytes(alterado), firma)


def test_firma_alterada_falla(claves):
    """voltear cualquier bit de la firma la invalida"""
    (pk, sk), _ = claves
    firma = rsa.sign(sk, b"hola")
    for posicion in (0, 10, 63):
        alterada = bytearray(firma)
        alterada[posicion] ^= 1
        assert not rsa.verify(pk, b"hola", bytes(alterada))


def test_firma_de_otra_clave_falla(claves):
    """la firma de b no verifica con la clave pública de a"""
    (pk_a, _), (_, sk_b) = claves
    assert not rsa.verify(pk_a, b"hola", rsa.sign(sk_b, b"hola"))


def test_crt_igual_a_firmar_con_d(claves):
    """ambos caminos dan exactamente la misma firma"""
    (_, sk), _ = claves
    assert rsa.sign(sk, b"crt", usar_crt=True) == rsa.sign(sk, b"crt", usar_crt=False)


def test_verify_nunca_lanza(claves):
    """largo incorrecto, firma mayor a n y vacía devuelven False"""
    (pk, _), _ = claves
    assert not rsa.verify(pk, b"x", b"")
    assert not rsa.verify(pk, b"x", b"\x01" * 10)
    assert not rsa.verify(pk, b"x", b"\xff" * 64)


def test_formato_del_relleno(claves):
    """s^e mod n da 00 01 ff... 00 digestinfo hash"""
    (pk, sk), _ = claves
    firma = rsa.sign(sk, b"relleno")
    em = pow(os2ip(firma), pk.e, pk.n).to_bytes(64, "big")
    assert em[:2] == b"\x00\x01"
    assert em.endswith(rsa.PREFIJO_SHA256 + hashlib.sha256(b"relleno").digest())
    # entre el 01 y el digestinfo hay solo ff y un separador 00
    cuerpo = em[2:-len(rsa.PREFIJO_SHA256) - 32]
    assert cuerpo[-1:] == b"\x00"
    assert set(cuerpo[:-1]) == {0xFF}


def test_n_tiene_el_tamano_pedido(claves):
    """n de 512 bits y e igual a 65537"""
    (pk, sk), _ = claves
    assert pk.n.bit_length() == 512
    assert pk.e == 65537
    assert sk.p * sk.q == sk.n
    assert pow(pow(12345, pk.e, pk.n), sk.d, pk.n) == 12345


def test_modulo_demasiado_corto():
    """con 256 bits no cabe el relleno de sha-256"""
    pk, sk = rsa.keygen(256)
    with pytest.raises(ValueError):
        rsa.sign(sk, b"x")
    assert not rsa.verify(pk, b"x", b"\x00" * 32)
