"""sha-256 según fips 180-4 escrito desde cero

qué hace: calcula el resumen de 32 bytes de cualquier mensaje con rellenado, bloques de 64 bytes y 64 rondas
matemática: construcción merkle-damgård con funciones ch, maj, sigma y suma módulo 2^32
cómo se prueba: tests/test_sha256.py con vectores oficiales y validación cruzada contra la librería estándar
qué decir en la defensa: cada bloque mezcla el mensaje con 8 variables de estado durante 64 rondas y el resultado se suma al estado anterior
"""
import struct

# máscara para trabajar siempre con 32 bits
MASCARA = 0xFFFFFFFF

# 64 constantes k, primeros 32 bits de las partes fraccionarias de las raíces cúbicas de los primeros 64 primos
K = [
    0x428A2F98, 0x71374491, 0xB5C0FBCF, 0xE9B5DBA5, 0x3956C25B, 0x59F111F1, 0x923F82A4, 0xAB1C5ED5,
    0xD807AA98, 0x12835B01, 0x243185BE, 0x550C7DC3, 0x72BE5D74, 0x80DEB1FE, 0x9BDC06A7, 0xC19BF174,
    0xE49B69C1, 0xEFBE4786, 0x0FC19DC6, 0x240CA1CC, 0x2DE92C6F, 0x4A7484AA, 0x5CB0A9DC, 0x76F988DA,
    0x983E5152, 0xA831C66D, 0xB00327C8, 0xBF597FC7, 0xC6E00BF3, 0xD5A79147, 0x06CA6351, 0x14292967,
    0x27B70A85, 0x2E1B2138, 0x4D2C6DFC, 0x53380D13, 0x650A7354, 0x766A0ABB, 0x81C2C92E, 0x92722C85,
    0xA2BFE8A1, 0xA81A664B, 0xC24B8B70, 0xC76C51A3, 0xD192E819, 0xD6990624, 0xF40E3585, 0x106AA070,
    0x19A4C116, 0x1E376C08, 0x2748774C, 0x34B0BCB5, 0x391C0CB3, 0x4ED8AA4A, 0x5B9CCA4F, 0x682E6FF3,
    0x748F82EE, 0x78A5636F, 0x84C87814, 0x8CC70208, 0x90BEFFFA, 0xA4506CEB, 0xBEF9A3F7, 0xC67178F2,
]

# valores iniciales del estado, raíces cuadradas de los primeros 8 primos
ESTADO_INICIAL = [
    0x6A09E667, 0xBB67AE85, 0x3C6EF372, 0xA54FF53A,
    0x510E527F, 0x9B05688C, 0x1F83D9AB, 0x5BE0CD19,
]


def _rotar_derecha(x, n):
    """rota los 32 bits de x hacia la derecha n posiciones"""
    return ((x >> n) | (x << (32 - n))) & MASCARA


def _rellenar(data):
    """agrega un bit 1, ceros y la longitud original en bits, hasta un múltiplo de 64 bytes"""
    longitud_bits = len(data) * 8
    # el byte 0x80 es el bit 1 seguido de siete ceros
    relleno = data + b"\x80"
    # se agregan ceros hasta dejar 8 bytes libres al final del bloque
    relleno += b"\x00" * ((56 - len(relleno)) % 64)
    # longitud original como entero de 64 bits big endian
    return relleno + struct.pack(">Q", longitud_bits)


def _extender_mensaje(bloque):
    """convierte el bloque de 64 bytes en 64 palabras de 32 bits
    las primeras 16 vienen del bloque y las demás se mezclan con sigma0 y sigma1"""
    w = list(struct.unpack(">16I", bloque))
    for t in range(16, 64):
        s0 = _rotar_derecha(w[t - 15], 7) ^ _rotar_derecha(w[t - 15], 18) ^ (w[t - 15] >> 3)
        s1 = _rotar_derecha(w[t - 2], 17) ^ _rotar_derecha(w[t - 2], 19) ^ (w[t - 2] >> 10)
        w.append((w[t - 16] + s0 + w[t - 7] + s1) & MASCARA)
    return w


def _comprimir(estado, bloque):
    """procesa un bloque de 64 bytes y devuelve el nuevo estado de 8 palabras
    ejecuta las 64 rondas y suma el resultado al estado anterior"""
    w = _extender_mensaje(bloque)
    a, b, c, d, e, f, g, h = estado
    for t in range(64):
        # sigma1 mezcla e, ch elige bits de f o g según e
        sigma1 = _rotar_derecha(e, 6) ^ _rotar_derecha(e, 11) ^ _rotar_derecha(e, 25)
        ch = (e & f) ^ (~e & MASCARA & g)
        temp1 = (h + sigma1 + ch + K[t] + w[t]) & MASCARA
        # sigma0 mezcla a, maj toma el bit mayoritario de a, b y c
        sigma0 = _rotar_derecha(a, 2) ^ _rotar_derecha(a, 13) ^ _rotar_derecha(a, 22)
        maj = (a & b) ^ (a & c) ^ (b & c)
        temp2 = (sigma0 + maj) & MASCARA
        # las variables se desplazan una posición y entran temp1 y temp2
        h, g, f = g, f, e
        e = (d + temp1) & MASCARA
        d, c, b = c, b, a
        a = (temp1 + temp2) & MASCARA
    # el estado nuevo es la suma módulo 2^32 con el anterior
    return [(x + y) & MASCARA for x, y in zip(estado, [a, b, c, d, e, f, g, h])]


def sha256(data):
    """resumen sha-256 de un mensaje en bytes
    rellena el mensaje, procesa cada bloque de 64 bytes y concatena el estado final"""
    relleno = _rellenar(data)
    estado = list(ESTADO_INICIAL)
    for inicio in range(0, len(relleno), 64):
        estado = _comprimir(estado, relleno[inicio:inicio + 64])
    return struct.pack(">8I", *estado)


def sha256_hex(data):
    """el mismo resumen pero escrito en hexadecimal"""
    return sha256(data).hex()
