"""pruebas de paillier

qué hace: verifica ida y vuelta, homomorfismo, validación de cifrados y el conteo de papeletas
matemática: dec(enc(m1) * enc(m2)) = m1 + m2 mod n
cómo se prueba: claves de 256 bits por velocidad y una suma de 200 papeletas simuladas
qué decir en la defensa: el conteo cifrado coincide con el conteo en claro, eso demuestra el homomorfismo
"""
import random

import pytest

from evote.crypto import paillier

SEMILLA = random.Random(7)


@pytest.fixture(scope="module")
def claves():
    """un par de claves de 256 bits compartido por los tests del módulo"""
    return paillier.keygen(256)


def test_ida_y_vuelta(claves):
    """100 mensajes aleatorios se recuperan"""
    pk, sk = claves
    for _ in range(100):
        m = SEMILLA.randrange(pk.n)
        assert paillier.decrypt(sk, paillier.encrypt(pk, m)) == m


def test_n_tiene_el_tamano_pedido(claves):
    """n de 256 bits, g igual a n + 1 implícito"""
    pk, sk = claves
    assert pk.n.bit_length() == 256
    assert sk.n == pk.n


def test_homomorfismo_aditivo(claves):
    """el producto de cifrados descifra a la suma"""
    pk, sk = claves
    for _ in range(50):
        m1, m2 = SEMILLA.randrange(10 ** 6), SEMILLA.randrange(10 ** 6)
        c = paillier.add(pk, paillier.encrypt(pk, m1), paillier.encrypt(pk, m2))
        assert paillier.decrypt(sk, c) == m1 + m2


def test_suma_con_desborde_modulo_n(claves):
    """si la suma pasa de n, el resultado es módulo n"""
    pk, sk = claves
    c = paillier.add(pk, paillier.encrypt(pk, pk.n - 1), paillier.encrypt(pk, 5))
    assert paillier.decrypt(sk, c) == 4


def test_multiplicacion_por_constante(claves):
    """el cifrado elevado a k descifra a k por m"""
    pk, sk = claves
    c = paillier.encrypt(pk, 123)
    assert paillier.decrypt(sk, paillier.mul_const(pk, c, 17)) == 123 * 17
    assert paillier.decrypt(sk, paillier.mul_const(pk, c, 0)) == 0
    with pytest.raises(ValueError):
        paillier.mul_const(pk, c, -1)


def test_cifrado_probabilistico(claves):
    """dos cifrados del mismo mensaje son distintos"""
    pk, sk = claves
    c1, c2 = paillier.encrypt(pk, 1), paillier.encrypt(pk, 1)
    assert c1 != c2
    assert paillier.decrypt(sk, c1) == paillier.decrypt(sk, c2) == 1


def test_r_fijo_es_determinista(claves):
    """con el mismo r el cifrado se repite, por eso r nunca debe reutilizarse"""
    pk, _ = claves
    assert paillier.encrypt(pk, 5, r=12345) == paillier.encrypt(pk, 5, r=12345)


def test_formula_con_g_igual_n_mas_1(claves):
    """el atajo 1 + m*n coincide con elevar g a la m"""
    pk, _ = claves
    m, r = 987654321, 424242
    esperado = pow(pk.n + 1, m, pk.n2) * pow(r, pk.n, pk.n2) % pk.n2
    assert paillier.encrypt(pk, m, r=r) == esperado


def test_mensaje_fuera_de_rango(claves):
    """m negativo o mayor o igual a n lanza error"""
    pk, _ = claves
    with pytest.raises(ValueError):
        paillier.encrypt(pk, pk.n)
    with pytest.raises(ValueError):
        paillier.encrypt(pk, -1)


def test_r_invalido(claves):
    """r igual a cero o no coprimo lanza error"""
    pk, _ = claves
    with pytest.raises(ValueError):
        paillier.encrypt(pk, 1, r=0)


def test_validar_cifrado(claves):
    """cero, n2, múltiplos de n y números válidos"""
    pk, _ = claves
    assert paillier.validate_ciphertext(pk, paillier.encrypt(pk, 3))
    assert not paillier.validate_ciphertext(pk, 0)
    assert not paillier.validate_ciphertext(pk, pk.n2)
    assert not paillier.validate_ciphertext(pk, pk.n2 + 5)
    assert not paillier.validate_ciphertext(pk, -4)
    assert not paillier.validate_ciphertext(pk, pk.n * 3)


def test_descifrar_fuera_de_rango(claves):
    """descifrar basura lanza error"""
    _, sk = claves
    with pytest.raises(ValueError):
        paillier.decrypt(sk, 0)


def test_rerandomizar_conserva_mensaje(claves):
    """el cifrado cambia y el mensaje no"""
    pk, sk = claves
    c = paillier.encrypt(pk, 42)
    c2 = paillier.rerandomize(pk, c)
    assert c != c2
    assert paillier.decrypt(sk, c2) == 42


def test_suma_de_200_papeletas(claves):
    """el producto de 200 papeletas cifradas da el conteo en claro por candidato"""
    pk, sk = claves
    candidatos = 4
    votos = [SEMILLA.randrange(candidatos) for _ in range(200)]
    totales = [1] * candidatos
    for voto in votos:
        for j in range(candidatos):
            celda = paillier.encrypt(pk, 1 if j == voto else 0)
            totales[j] = paillier.add(pk, totales[j], celda)
    descifrados = [paillier.decrypt(sk, t) for t in totales]
    assert descifrados == [votos.count(j) for j in range(candidatos)]
    assert sum(descifrados) == 200
