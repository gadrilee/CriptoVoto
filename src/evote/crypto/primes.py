"""generación y prueba de números primos

qué hace: criba de eratóstenes, prueba de miller-rabin y generador de primos de n bits
matemática: si n-1 = 2^s * d con d impar, un primo cumple a^d = 1 o a^(2^r * d) = -1 para algún r
cómo se prueba: tests/test_primes.py con primos conocidos, números de carmichael y un miller-rabin independiente
qué decir en la defensa: un compuesto engaña a una base con probabilidad menor a 1/4, con k rondas el error es 4^-k
"""
import secrets

from evote.crypto.math_utils import mod_pow


def _criba(limite):
    """criba de eratóstenes, tacha los múltiplos de cada primo hasta el límite"""
    es_primo = [True] * limite
    es_primo[0] = es_primo[1] = False
    for i in range(2, int(limite ** 0.5) + 1):
        if es_primo[i]:
            for multiplo in range(i * i, limite, i):
                es_primo[multiplo] = False
    return [i for i, primo in enumerate(es_primo) if primo]


# primos menores a 1000, se calculan una sola vez al importar
SMALL_PRIMES = _criba(1000)

# con estas 12 bases la prueba es determinista para n menor a este límite
BASES_DETERMINISTAS = [2, 3, 5, 7, 11, 13, 17, 19, 23, 29, 31, 37]
LIMITE_DETERMINISTA = 3_300_000_000_000_000_000_000_000


def _descomponer(n):
    """escribe n-1 como 2^s * d con d impar, dividiendo entre 2 mientras sea par"""
    d = n - 1
    s = 0
    while d % 2 == 0:
        d //= 2
        s += 1
    return s, d


def _es_testigo(a, n, s, d):
    """devuelve True si la base a prueba que n es compuesto
    calcula a^d y luego eleva al cuadrado hasta s veces buscando n-1"""
    x = mod_pow(a, d, n)
    if x == 1 or x == n - 1:
        return False
    for _ in range(s - 1):
        # cada cuadrado sube el exponente de d a 2d, 4d, y así hasta 2^(s-1) * d
        x = x * x % n
        if x == n - 1:
            return False
    return True


def is_probable_prime(n, rounds=40):
    """prueba de primalidad de miller-rabin precedida de división por primos pequeños
    si n es menor al límite usa bases fijas, si no usa bases aleatorias"""
    if n < 2:
        return False
    # descarta divisibles por primos pequeños, y acepta los primos pequeños mismos
    for p in SMALL_PRIMES:
        if n == p:
            return True
        if n % p == 0:
            return False
    s, d = _descomponer(n)
    if n < LIMITE_DETERMINISTA:
        bases = BASES_DETERMINISTAS
    else:
        # bases aleatorias entre 2 y n-2 con entropía del sistema operativo
        bases = [secrets.randbelow(n - 3) + 2 for _ in range(rounds)]
    for a in bases:
        if _es_testigo(a, n, s, d):
            return False
    return True


def generate_prime(bits):
    """genera un primo de exactamente bits bits
    fija los dos bits altos, para que p*q tenga 2*bits bits, y el bit bajo, para que sea impar"""
    if bits < 4:
        raise ValueError("se necesitan al menos 4 bits")
    while True:
        candidato = secrets.randbits(bits)
        # dos bits altos en 1 y bit bajo en 1
        candidato |= (1 << (bits - 1)) | (1 << (bits - 2)) | 1
        if is_probable_prime(candidato):
            return candidato
