"""directivas especiales del markdown del informe

qué hace: convierte codigo, tabla, figura, pytest y captura en bloques normales
matemática: ninguna, extrae código con ast y lee cifras de bench.json
cómo se prueba: scripts/build_report.py las resuelve al construir y falla si una función no existe
qué decir en la defensa: el código del informe se extrae del fuente real, así nunca queda desactualizado
"""
import ast
import json
import subprocess
import sys
import textwrap
import xml.etree.ElementTree as ET
from pathlib import Path

DESCRIPCIONES_TEST = {
    "test_math_utils": "aritmética modular contra pow de python",
    "test_primes": "criba, miller-rabin y generación de primos",
    "test_sha256": "sha-256 con vectores oficiales y validación cruzada",
    "test_hmac_kdf": "hmac y pbkdf2 con rfc 4231 y vectores conocidos",
    "test_paillier": "paillier, homomorfismo y suma de 200 papeletas",
    "test_rsa": "firma rsa, crt y manipulación de bits",
    "test_core_flow": "flujo completo de la elección con 2, 3 y 5 candidatos",
    "test_attacks": "ataques contra la urna, el ledger y el login",
    "test_web": "recorrido web y ataques de sesión y csrf",
    "test_lab": "laboratorio didáctico",
    "test_rules": "reglas de código r1 y r9",
}

TITULOS_FIGURA = {
    "bench_keygen": "Tiempo de generación de claves de Paillier y RSA por tamaño de clave",
    "bench_ops": "Tiempo de las operaciones criptográficas por tamaño de clave",
}


def _buscar_funcion(arbol, nombre):
    """busca una función o método, un método se escribe Clase.metodo"""
    partes = nombre.split(".")
    nodos = arbol.body
    for indice, parte in enumerate(partes):
        encontrado = None
        for nodo in nodos:
            if isinstance(nodo, (ast.FunctionDef, ast.ClassDef)) and nodo.name == parte:
                encontrado = nodo
        if encontrado is None:
            return None
        if indice == len(partes) - 1:
            return encontrado
        nodos = encontrado.body
    return None


def extraer_codigo(raiz, argumento):
    """extrae el código fuente completo de una función con su docstring y comentarios"""
    ruta, _, nombre = argumento.rpartition(":")
    archivo = Path(raiz) / ruta
    if not archivo.exists() or not nombre:
        raise ValueError("directiva codigo inválida: %s" % argumento)
    texto = archivo.read_text(encoding="utf-8")
    nodo = _buscar_funcion(ast.parse(texto), nombre)
    if nodo is None:
        raise ValueError("no existe %s en %s" % (nombre, ruta))
    lineas = texto.split("\n")[nodo.lineno - 1:nodo.end_lineno]
    return ("code", "python", textwrap.dedent("\n".join(lineas)))


def tabla_benchmark(raiz):
    """tabla de tiempos desde bench.json, en milisegundos"""
    archivo = Path(raiz) / "docs" / "informe" / "figuras" / "bench.json"
    if not archivo.exists():
        raise FileNotFoundError("falta bench.json, ejecute python scripts/benchmark.py")
    datos = json.loads(archivo.read_text())
    tamanos = sorted(datos["tamanos"], key=int)
    filas = [["Operación"] + ["%s bits" % t for t in tamanos]]
    operaciones = [
        ("Generar claves Paillier", "paillier_keygen"), ("Cifrar con Paillier", "paillier_encrypt"),
        ("Descifrar con Paillier", "paillier_decrypt"), ("Sumar dos cifrados", "paillier_add"),
        ("Generar claves RSA", "rsa_keygen"), ("Firmar con RSA y CRT", "rsa_sign"), ("Verificar firma RSA", "rsa_verify"),
    ]
    for nombre, clave in operaciones:
        filas.append([nombre] + ["%.3f" % (datos["tamanos"][t][clave] * 1000) for t in tamanos])
    sha = datos["sha256"]
    nota = "Medianas en milisegundos de %d corridas, %d en la generación de claves. SHA-256 propio: %.2f MB/s, hashlib: %.0f MB/s." % (
        datos["corridas"], datos["corridas_keygen"], sha["propio_mb_s"], sha["hashlib_mb_s"])
    return [("table", "Tiempos medianos por operación y tamaño de clave, en milisegundos", filas), ("para", "Nota: " + nota)]


def figura_benchmark(raiz, nombre):
    """figura del benchmark ya generada por benchmark.py"""
    ruta = Path("docs") / "informe" / "figuras" / (nombre + ".png")
    if not (Path(raiz) / ruta).exists():
        raise FileNotFoundError("falta %s, ejecute python scripts/benchmark.py" % ruta)
    return [("image", TITULOS_FIGURA.get(nombre, nombre), str(ruta))]


def ejecutar_pytest(raiz, usar_cache):
    """corre pytest con salida junit y la resume por archivo, o reutiliza el último resumen"""
    cache = Path(raiz) / "docs" / "informe" / "figuras" / "pytest_resumen.json"
    if usar_cache and cache.exists():
        return json.loads(cache.read_text())
    xml = Path(raiz) / "docs" / "informe" / "salida" / "pytest.xml"
    xml.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run([sys.executable, "-m", "pytest", "-q", "--junitxml", str(xml)], cwd=str(raiz), capture_output=True, text=True)
    resumen = _resumir_junit(xml)
    cache.write_text(json.dumps(resumen, indent=2))
    return resumen


def _resumir_junit(xml):
    """agrupa los casos de prueba por archivo"""
    raiz = ET.parse(xml).getroot()
    suite = raiz if raiz.tag == "testsuite" else raiz.find("testsuite")
    archivos = {}
    for caso in suite.iter("testcase"):
        archivo = caso.get("classname", "").split(".")[-1]
        entrada = archivos.setdefault(archivo, {"pruebas": 0, "fallos": 0})
        entrada["pruebas"] += 1
        if caso.find("failure") is not None or caso.find("error") is not None:
            entrada["fallos"] += 1
    return {"archivos": archivos, "tiempo": float(suite.get("time", 0))}


def tabla_pytest(raiz, usar_cache):
    """tabla de casos de prueba con el resultado real de pytest"""
    resumen = ejecutar_pytest(raiz, usar_cache)
    filas = [["Archivo de pruebas", "Qué se prueba", "Pruebas", "Resultado"]]
    total = fallos = 0
    for archivo in sorted(resumen["archivos"]):
        datos = resumen["archivos"][archivo]
        total += datos["pruebas"]
        fallos += datos["fallos"]
        resultado = "todas pasan" if datos["fallos"] == 0 else "%d fallan" % datos["fallos"]
        filas.append([archivo + ".py", DESCRIPCIONES_TEST.get(archivo, "-"), str(datos["pruebas"]), resultado])
    filas.append(["Total", "", str(total), "todas pasan" if fallos == 0 else "%d fallan" % fallos])
    if fallos:
        raise RuntimeError("hay pruebas que fallan, el informe no se genera con pytest en rojo")
    nota = "Resultado de ejecutar pytest -q sobre todo el repositorio, %d pruebas en %.1f segundos." % (total, resumen["tiempo"])
    return [("table", "Casos de prueba automatizados y resultado obtenido", filas), ("para", "Nota: " + nota)]


def resolver_directiva(raiz, nombre, argumento, usar_cache):
    """devuelve la lista de bloques que reemplaza a una directiva"""
    if nombre == "codigo":
        return [extraer_codigo(raiz, argumento)]
    if nombre == "tabla" and argumento == "benchmark":
        return tabla_benchmark(raiz)
    if nombre == "figura":
        return figura_benchmark(raiz, argumento)
    if nombre == "pytest":
        return tabla_pytest(raiz, usar_cache)
    if nombre == "captura":
        return [("placeholder", argumento)]
    raise ValueError("directiva desconocida: {{%s:%s}}" % (nombre, argumento))
