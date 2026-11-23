"""aritmética modular básica hecha a mano

qué hace: exponenciación modular, mcd, mcm, euclides extendido, inverso modular, i2osp y os2ip
matemática: a^e mod m por cuadrado y multiplicación, mcd por restos, a*x + b*y = mcd con euclides extendido
cómo se prueba: tests/test_math_utils.py compara con pow de python en 2000 casos aleatorios
qué decir en la defensa: el inverso de a mod m existe solo si mcd de a y m es 1, y sale de los coeficientes de bezout
"""


def mod_pow(base, exp, mod):
    """exponenciación rápida por cuadrado y multiplicación
    recorre los bits del exponente de menor a mayor y acumula el resultado"""
    if exp < 0:
        raise ValueError("el exponente no puede ser negativo")
    if mod <= 0:
        raise ValueError("el módulo debe ser positivo")
    # con módulo 1 todo resultado es 0
    if mod == 1:
        return 0
    resultado = 1
    base = base % mod
    while exp > 0:
        # si el bit actual es 1, se multiplica el acumulado por la base
        if exp & 1:
            resultado = resultado * base % mod
        # se eleva la base al cuadrado para el siguiente bit
        base = base * base % mod
        exp >>= 1
    return resultado


def gcd(a, b):
    """máximo común divisor por el algoritmo de euclides
    reemplaza el par por b y el resto hasta que el resto sea cero"""
    a, b = abs(a), abs(b)
    while b != 0:
        a, b = b, a % b
    return a


def lcm(a, b):
    """mínimo común múltiplo usando la relación mcm = a*b / mcd"""
    if a == 0 or b == 0:
        return 0
    return abs(a // gcd(a, b) * b)


def egcd(a, b):
    """euclides extendido iterativo, devuelve g, x, y con a*x + b*y = g
    mantiene en cada paso los coeficientes que expresan el resto actual"""
    x_prev, x_curr = 1, 0
    y_prev, y_curr = 0, 1
    while b != 0:
        cociente = a // b
        # el resto nuevo se escribe como combinación de a y b originales
        a, b = b, a - cociente * b
        x_prev, x_curr = x_curr, x_prev - cociente * x_curr
        y_prev, y_curr = y_curr, y_prev - cociente * y_curr
    # si a quedó negativo se cambia el signo de todo para devolver un mcd positivo
    if a < 0:
        return -a, -x_prev, -y_prev
    return a, x_prev, y_prev


def mod_inverse(a, m):
    """inverso de a módulo m usando los coeficientes de euclides extendido
    si el mcd no es 1, no existe inverso y se lanza ValueError"""
    if m <= 0:
        raise ValueError("el módulo debe ser positivo")
    g, x, _ = egcd(a % m, m)
    if g != 1:
        raise ValueError("el inverso modular no existe")
    return x % m


def i2osp(x, length):
    """entero a bytes de longitud fija, big endian, según rfc 8017
    falla si el entero no cabe en la longitud pedida"""
    if x < 0 or x >= 256 ** length:
        raise ValueError("entero demasiado grande para la longitud")
    return x.to_bytes(length, "big")


def os2ip(data):
    """bytes a entero, big endian, según rfc 8017"""
    return int.from_bytes(data, "big")
