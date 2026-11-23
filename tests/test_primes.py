"""pruebas de primes con primos conocidos, carmichael y un miller-rabin independiente

qué hace: verifica la criba, is_probable_prime y generate_prime
matemática: los números de carmichael engañan a fermat pero no a miller-rabin
cómo se prueba: casos conocidos y un segundo miller-rabin escrito en el test con pow nativo
qué decir en la defensa: 561 pasa la prueba de fermat para toda base coprima y aun así miller-rabin lo rechaza
"""
import random

from evote.crypto.primes import SMALL_PRIMES, generate_prime, is_probable_prime

PRIMOS_CONOCIDOS = [2, 3, 5, 97, 997, 2 ** 31 - 1, 2 ** 61 - 1, 2 ** 89 - 1, 2 ** 127 - 1]
COMPUESTOS = [0, 1, 4, 561, 1105, 1729, 2465, 2821, 6601, 8911, 2 ** 127 + 1]
CARMICHAEL = [561, 1105, 1729, 2465, 2821, 6601, 8911, 41041, 825265]


def miller_rabin_independiente(n, rondas=30):
    """segundo miller-rabin escrito aparte, usa pow nativo y bases de random"""
    if n < 2:
        return False
    for p in (2, 3, 5, 7, 11, 13):
        if n % p == 0:
            return n == p
    d, s = n - 1, 0
    while d % 2 == 0:
        d //= 2
        s += 1
    gen = random.Random(n)
    for _ in range(rondas):
        a = gen.randrange(2, n - 1)
        x = pow(a, d, n)
        if x in (1, n - 1):
            continue
        for _ in range(s - 1):
            x = x * x % n
            if x == n - 1:
                break
        else:
            return False
    return True


def test_criba_pequena():
    """los primos pequeños son los 168 primos menores a 1000"""
    assert len(SMALL_PRIMES) == 168
    assert SMALL_PRIMES[:5] == [2, 3, 5, 7, 11]
    assert SMALL_PRIMES[-1] == 997


def test_primos_conocidos():
    """todos los primos conocidos se aceptan"""
    for p in PRIMOS_CONOCIDOS:
        assert is_probable_prime(p), p


def test_compuestos_conocidos():
    """los compuestos conocidos se rechazan"""
    for c in COMPUESTOS:
        assert not is_probable_prime(c), c


def test_carmichael_rechazados():
    """los números de carmichael se rechazan"""
    for c in CARMICHAEL:
        assert not is_probable_prime(c), c


def test_producto_de_dos_primos_grandes():
    """un semiprimo de 256 bits es compuesto"""
    p = generate_prime(128)
    q = generate_prime(128)
    assert not is_probable_prime(p * q)


def test_concuerda_con_independiente_hasta_5000():
    """para todos los enteros pequeños coincide con el miller-rabin del test"""
    for n in range(0, 5000):
        assert is_probable_prime(n) == miller_rabin_independiente(n), n


def test_generate_prime_256_bits():
    """el primo generado tiene exactamente 256 bits y es primo"""
    p = generate_prime(256)
    assert p.bit_length() == 256
    assert miller_rabin_independiente(p)
    assert p >> 254 == 0b11


def test_producto_tiene_el_doble_de_bits():
    """gracias a los dos bits altos, p*q tiene 2*bits bits"""
    for _ in range(5):
        p, q = generate_prime(64), generate_prime(64)
        assert (p * q).bit_length() == 128
