"""cifrado homomórfico aditivo de paillier con g = n + 1

qué hace: genera claves, cifra, descifra y opera sobre cifrados sin descifrarlos
matemática: c = g^m * r^n mod n^2 y m = L(c^lam mod n^2) * mu mod n con L(u) = (u - 1) / n
cómo se prueba: tests/test_paillier.py con ida y vuelta, homomorfismo y suma de 200 papeletas simuladas
qué decir en la defensa: multiplicar dos cifrados suma los mensajes porque g^m1 * g^m2 = g^(m1+m2) y r1^n * r2^n = (r1*r2)^n
"""
import secrets
from dataclasses import dataclass

from evote.crypto.math_utils import gcd, lcm, mod_inverse, mod_pow
from evote.crypto.primes import generate_prime


@dataclass(frozen=True)
class PublicKey:
    """clave pública, solo contiene el módulo n"""

    n: int

    @property
    def n2(self):
        """n al cuadrado, el módulo donde viven los cifrados"""
        return self.n * self.n


@dataclass(frozen=True)
class PrivateKey:
    """clave privada con lam, mu y n, nunca guarda p ni q"""

    lam: int
    mu: int
    n: int

    @property
    def n2(self):
        """n al cuadrado"""
        return self.n * self.n


def keygen(bits=1024):
    """genera un par de claves paillier con n de unos bits bits
    toma dos primos distintos y exige que mcd de n y phi sea 1"""
    while True:
        p = generate_prime(bits // 2)
        q = generate_prime(bits // 2)
        if p == q:
            continue
        n = p * q
        # con primos de igual tamaño esta condición casi siempre se cumple
        if gcd(n, (p - 1) * (q - 1)) != 1:
            continue
        # lam es el mcm de p-1 y q-1, el orden máximo de los elementos
        lam = lcm(p - 1, q - 1)
        # con g = n + 1 se cumple L(g^lam mod n^2) = lam mod n, así mu es su inverso
        mu = mod_inverse(lam, n)
        return PublicKey(n), PrivateKey(lam, mu, n)


def aleatorio_coprimo(n):
    """elige r en [1, n) con mcd de r y n igual a 1, con entropía del sistema"""
    while True:
        r = secrets.randbelow(n - 1) + 1
        if gcd(r, n) == 1:
            return r


def encrypt(pk, m, r=None):
    """cifra m con c = g^m * r^n mod n^2
    como g = n + 1, g^m es simplemente 1 + m*n mod n^2, sin exponenciar"""
    if not 0 <= m < pk.n:
        raise ValueError("el mensaje debe cumplir 0 <= m < n")
    # r solo se pasa explícitamente en tests deterministas
    if r is None:
        r = aleatorio_coprimo(pk.n)
    elif not 1 <= r < pk.n or gcd(r, pk.n) != 1:
        raise ValueError("r debe estar en [1, n) y ser coprimo con n")
    n2 = pk.n2
    # g^m mod n^2 por el binomio, (1 + n)^m = 1 + m*n mod n^2
    g_a_la_m = (1 + m * pk.n) % n2
    # r^n oculta el mensaje con un factor aleatorio
    mascara = mod_pow(r, pk.n, n2)
    return g_a_la_m * mascara % n2


def validate_ciphertext(pk, c):
    """un cifrado válido cumple 0 < c < n^2 y mcd de c y n igual a 1
    la urna lo usa para rechazar números arbitrarios"""
    return 0 < c < pk.n2 and gcd(c, pk.n) == 1


def decrypt(sk, c):
    """descifra con m = L(c^lam mod n^2) * mu mod n
    elevar a lam elimina r^n y deja 1 + m*lam*n, de ahí se despeja m"""
    n, n2 = sk.n, sk.n2
    if not 0 < c < n2:
        raise ValueError("cifrado fuera de rango")
    # u = c^lam mod n^2 es igual a 1 + m*lam*n
    u = mod_pow(c, sk.lam, n2)
    # la función l de u es (u - 1) / n, da m*lam mod n, y mu cancela lam
    return (u - 1) // n * sk.mu % n


def add(pk, c1, c2):
    """suma homomórfica, el producto de cifrados cifra la suma de los mensajes"""
    return c1 * c2 % pk.n2


def mul_const(pk, c, k):
    """multiplica el mensaje por una constante k elevando el cifrado a la k"""
    if k < 0:
        raise ValueError("la constante no puede ser negativa")
    return mod_pow(c, k, pk.n2)


def rerandomize(pk, c):
    """renueva la aleatoriedad multiplicando por un cifrado de cero
    el mensaje no cambia pero el cifrado se ve distinto"""
    return c * encrypt(pk, 0) % pk.n2
