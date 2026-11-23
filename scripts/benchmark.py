"""mide los tiempos de paillier, rsa y sha-256 con claves de 512, 1024 y 2048 bits

qué hace: repite cada operación y guarda la mediana en json, dos gráficos png y una tabla markdown
matemática: ninguna nueva, mide el costo de las exponenciaciones modulares de n y n^2
cómo se prueba: se ejecuta a mano, los tests de rsa y paillier ya validan la corrección
qué decir en la defensa: duplicar los bits multiplica por unas ocho veces el costo de las operaciones con exponente grande
"""
import argparse
import hashlib
import json
import os
import statistics
import sys
import time
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "src"))

import matplotlib  # noqa: E402

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

from evote.crypto import paillier, rsa  # noqa: E402
from evote.crypto.sha256 import sha256  # noqa: E402

TAMANOS = [512, 1024, 2048]
SALIDA = RAIZ / "docs" / "informe" / "figuras"


class Progreso:
    """barra de progreso simple en una línea"""

    def __init__(self, total):
        """guarda el total de pasos"""
        self.total = total
        self.hecho = 0

    def avanzar(self, texto):
        """suma un paso y repinta la barra"""
        self.hecho += 1
        lleno = int(30 * self.hecho / self.total)
        print("\r[%s%s] %d/%d %-28s" % ("#" * lleno, "-" * (30 - lleno), self.hecho, self.total, texto), end="", flush=True)


def mediana_de(funcion, repeticiones):
    """ejecuta la función varias veces y devuelve la mediana en segundos"""
    tiempos = []
    for _ in range(repeticiones):
        inicio = time.perf_counter()
        funcion()
        tiempos.append(time.perf_counter() - inicio)
    return statistics.median(tiempos)


def medir_tamano(bits, progreso, corridas, corridas_keygen):
    """mide todas las operaciones para un tamaño de clave"""
    resultado = {}
    # el keygen se repite menos veces porque es lo más lento
    guardado = {}

    def keygen_paillier():
        """genera y recuerda el último par"""
        guardado["p"] = paillier.keygen(bits)

    resultado["paillier_keygen"] = mediana_de(keygen_paillier, corridas_keygen)
    progreso.avanzar("paillier keygen %d" % bits)
    pk, sk = guardado["p"]
    c = paillier.encrypt(pk, 1)
    resultado["paillier_encrypt"] = mediana_de(lambda: paillier.encrypt(pk, 1), corridas)
    resultado["paillier_decrypt"] = mediana_de(lambda: paillier.decrypt(sk, c), corridas)
    resultado["paillier_add"] = mediana_de(lambda: paillier.add(pk, c, c), corridas)
    progreso.avanzar("paillier ops %d" % bits)

    def keygen_rsa():
        """genera y recuerda el último par"""
        guardado["r"] = rsa.keygen(bits)

    resultado["rsa_keygen"] = mediana_de(keygen_rsa, corridas_keygen)
    progreso.avanzar("rsa keygen %d" % bits)
    rpk, rsk = guardado["r"]
    firma = rsa.sign(rsk, b"mensaje de benchmark")
    resultado["rsa_sign"] = mediana_de(lambda: rsa.sign(rsk, b"mensaje de benchmark"), corridas)
    resultado["rsa_verify"] = mediana_de(lambda: rsa.verify(rpk, b"mensaje de benchmark", firma), corridas)
    progreso.avanzar("rsa ops %d" % bits)
    return resultado


def medir_sha256(progreso):
    """velocidad de sha-256 propio frente al de la librería estándar, en mb por segundo"""
    datos = os.urandom(256 * 1024)
    propio = mediana_de(lambda: sha256(datos), 3)
    libreria = mediana_de(lambda: hashlib.sha256(datos).digest(), 3)
    progreso.avanzar("sha-256")
    mb = len(datos) / (1024 * 1024)
    return {"propio_mb_s": mb / propio, "hashlib_mb_s": mb / libreria}


def grafico_barras(datos, claves, etiquetas, titulo, ruta):
    """barras agrupadas por tamaño de clave en escala logarítmica"""
    figura, eje = plt.subplots(figsize=(8, 4.2))
    ancho = 0.8 / len(claves)
    for i, clave in enumerate(claves):
        valores = [datos["tamanos"][str(b)][clave] * 1000 for b in TAMANOS]
        posiciones = [j + i * ancho for j in range(len(TAMANOS))]
        eje.bar(posiciones, valores, ancho, label=etiquetas[i])
    eje.set_xticks([j + ancho * (len(claves) - 1) / 2 for j in range(len(TAMANOS))])
    eje.set_xticklabels(["%d bits" % b for b in TAMANOS])
    eje.set_yscale("log")
    eje.set_ylabel("tiempo en milisegundos, escala logarítmica")
    eje.set_title(titulo)
    eje.legend(fontsize=8)
    eje.grid(axis="y", alpha=0.3)
    figura.tight_layout()
    figura.savefig(ruta, dpi=160)
    plt.close(figura)


def tabla_markdown(datos):
    """tabla con los tiempos en milisegundos por operación y tamaño"""
    filas = [
        ("keygen paillier", "paillier_keygen"), ("cifrar paillier", "paillier_encrypt"),
        ("descifrar paillier", "paillier_decrypt"), ("sumar cifrados", "paillier_add"),
        ("keygen rsa", "rsa_keygen"), ("firmar rsa con crt", "rsa_sign"), ("verificar rsa", "rsa_verify"),
    ]
    lineas = ["| operación | " + " | ".join("%d bits" % b for b in TAMANOS) + " |", "|---|" + "---|" * len(TAMANOS)]
    for nombre, clave in filas:
        valores = ["%.3f ms" % (datos["tamanos"][str(b)][clave] * 1000) for b in TAMANOS]
        lineas.append("| %s | %s |" % (nombre, " | ".join(valores)))
    sha = datos["sha256"]
    lineas.append("")
    lineas.append("sha-256 propio: %.3f MB/s, hashlib: %.1f MB/s" % (sha["propio_mb_s"], sha["hashlib_mb_s"]))
    return "\n".join(lineas) + "\n"


def main():
    """corre todo el benchmark, o una versión rápida con --rapido para probar el script"""
    parser = argparse.ArgumentParser(description="benchmark de criptovoto")
    parser.add_argument("--rapido", action="store_true", help="solo 512 bits y 1 corrida, para probar el script")
    args = parser.parse_args()
    global TAMANOS
    if args.rapido:
        TAMANOS = [512]
    corridas, corridas_keygen = (1, 1) if args.rapido else (5, 3)
    progreso = Progreso(len(TAMANOS) * 4 + 1)
    datos = {"tamanos": {}, "corridas": corridas, "corridas_keygen": corridas_keygen}
    for bits in TAMANOS:
        datos["tamanos"][str(bits)] = medir_tamano(bits, progreso, corridas, corridas_keygen)
    datos["sha256"] = medir_sha256(progreso)
    print()
    SALIDA.mkdir(parents=True, exist_ok=True)
    (SALIDA / "bench.json").write_text(json.dumps(datos, indent=2))
    grafico_barras(datos, ["paillier_keygen", "rsa_keygen"], ["keygen paillier", "keygen rsa"],
                   "generación de claves", SALIDA / "bench_keygen.png")
    grafico_barras(datos, ["paillier_encrypt", "paillier_decrypt", "paillier_add", "rsa_sign", "rsa_verify"],
                   ["cifrar paillier", "descifrar paillier", "sumar cifrados", "firmar rsa", "verificar rsa"],
                   "operaciones por tamaño de clave", SALIDA / "bench_ops.png")
    (SALIDA / "bench_tabla.md").write_text(tabla_markdown(datos))
    print((SALIDA / "bench_tabla.md").read_text())


if __name__ == "__main__":
    main()
