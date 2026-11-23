"""pruebas de math_utils contra las funciones nativas de python

qué hace: compara mod_pow, mod_inverse, egcd, gcd, lcm, i2osp y os2ip con valores de referencia
matemática: pow de python con tres argumentos es la referencia de la exponenciación modular
cómo se prueba: 2000 casos aleatorios y casos borde
qué decir en la defensa: los tests usan pow solo para validar, el código del sistema no lo usa
"""
import math
import random

import pytest

from evote.crypto.math_utils import egcd, gcd, i2osp, lcm, mod_inverse, mod_pow, os2ip

SEMILLA = random.Random(12345)


def test_mod_pow_contra_pow_nativo():
    """2000 casos aleatorios de base, exponente y módulo"""
    for _ in range(2000):
        base = SEMILLA.getrandbits(SEMILLA.randint(1, 200))
        exp = SEMILLA.getrandbits(SEMILLA.randint(1, 200))
        mod = SEMILLA.getrandbits(SEMILLA.randint(2, 200)) | 1
        assert mod_pow(base, exp, mod) == pow(base, exp, mod)


def test_mod_pow_casos_borde():
    """exponente cero, módulo uno y errores"""
    assert mod_pow(5, 0, 7) == 1
    assert mod_pow(5, 0, 1) == 0
    assert mod_pow(0, 5, 7) == 0
    assert mod_pow(7, 3, 1) == 0
    with pytest.raises(ValueError):
        mod_pow(2, -1, 7)
    with pytest.raises(ValueError):
        mod_pow(2, 3, 0)
    with pytest.raises(ValueError):
        mod_pow(2, 3, -5)


def test_gcd_y_lcm_contra_math():
    """mcd y mcm coinciden con la librería estándar"""
    for _ in range(2000):
        a = SEMILLA.getrandbits(SEMILLA.randint(1, 100))
        b = SEMILLA.getrandbits(SEMILLA.randint(1, 100))
        assert gcd(a, b) == math.gcd(a, b)
        assert lcm(a, b) == math.lcm(a, b)
    assert gcd(0, 0) == 0
    assert gcd(0, 9) == 9
    assert lcm(0, 9) == 0


def test_egcd_identidad_de_bezout():
    """a*x + b*y debe ser igual al mcd devuelto"""
    for _ in range(2000):
        a = SEMILLA.getrandbits(SEMILLA.randint(1, 100))
        b = SEMILLA.getrandbits(SEMILLA.randint(1, 100))
        g, x, y = egcd(a, b)
        assert g == math.gcd(a, b)
        assert a * x + b * y == g


def test_mod_inverse_contra_pow_nativo():
    """el inverso coincide con pow(a, -1, m) cuando existe"""
    comprobados = 0
    while comprobados < 2000:
        m = SEMILLA.getrandbits(SEMILLA.randint(2, 200)) | 1
        a = SEMILLA.getrandbits(SEMILLA.randint(1, 200))
        if math.gcd(a, m) != 1:
            with pytest.raises(ValueError):
                mod_inverse(a, m)
            continue
        assert mod_inverse(a, m) == pow(a, -1, m)
        assert a * mod_inverse(a, m) % m == 1 % m
        comprobados += 1


def test_mod_inverse_errores():
    """sin inverso y módulo inválido lanzan error"""
    with pytest.raises(ValueError):
        mod_inverse(6, 9)
    with pytest.raises(ValueError):
        mod_inverse(3, 0)


def test_i2osp_os2ip_ida_y_vuelta():
    """convertir a bytes y volver da el mismo entero"""
    for _ in range(500):
        x = SEMILLA.getrandbits(256)
        assert os2ip(i2osp(x, 32)) == x
    assert i2osp(1, 4) == b"\x00\x00\x00\x01"
    assert os2ip(b"") == 0
    with pytest.raises(ValueError):
        i2osp(256, 1)
    with pytest.raises(ValueError):
        i2osp(-1, 4)
