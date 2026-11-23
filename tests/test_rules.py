"""verifica automáticamente las reglas del proyecto sobre el código fuente

qué hace: revisa con ast y tokenize las reglas r1 prohibiciones, r4 docstring de módulo, r5 capas y r9 estilo
matemática: ninguna, analiza el árbol sintáctico del código sin ejecutarlo
cómo se prueba: una prueba por archivo, el nombre del archivo aparece en el reporte si falla
qué decir en la defensa: el profesor puede correr este archivo y comprobar que src no usa hashlib, hmac ni pow de tres argumentos
"""
import ast
import io
import re
import shutil
import subprocess
import tokenize
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[1]
SRC = RAIZ / "src"
CARPETAS_ESTILO = [RAIZ / "src", RAIZ / "scripts", RAIZ / "tests"]
MODULOS_PROHIBIDOS = {"hashlib", "hmac", "random", "cryptography", "Crypto", "nacl", "gmpy2", "sympy"}
SECCIONES_DOCSTRING = ("qué hace:", "matemática:", "cómo se prueba:", "qué decir en la defensa:")


def archivos_python(carpetas):
    """todos los .py de las carpetas, sin cachés ni entornos virtuales"""
    resultado = []
    for carpeta in carpetas:
        resultado += [p for p in sorted(Path(carpeta).rglob("*.py")) if ".venv" not in p.parts and "__pycache__" not in p.parts]
    return resultado


def nombre_corto(ruta):
    """ruta relativa a la raíz, sirve de identificador en los reportes"""
    return str(ruta.relative_to(RAIZ))


ARCHIVOS_SRC = archivos_python([SRC])
ARCHIVOS_ESTILO = archivos_python(CARPETAS_ESTILO)


def modulos_importados(arbol):
    """nombres completos de los módulos importados, por ejemplo evote.core.auth"""
    nombres = []
    for nodo in ast.walk(arbol):
        if isinstance(nodo, ast.Import):
            nombres += [a.name for a in nodo.names]
        elif isinstance(nodo, ast.ImportFrom) and nodo.module:
            nombres.append(nodo.module)
            nombres += ["%s.%s" % (nodo.module, a.name) for a in nodo.names]
    return nombres


def llamadas_prohibidas(arbol):
    """lista de llamadas a pow con tres argumentos, a pow con exponente -1, o a math.gcd y math.lcm"""
    problemas = []
    for nodo in ast.walk(arbol):
        if not isinstance(nodo, ast.Call):
            continue
        funcion = nodo.func
        if isinstance(funcion, ast.Name) and funcion.id == "pow":
            if len(nodo.args) >= 3:
                problemas.append("pow con tres argumentos en la línea %d" % nodo.lineno)
            if len(nodo.args) >= 2 and ast.unparse(nodo.args[1]) == "-1":
                problemas.append("pow con exponente -1 en la línea %d" % nodo.lineno)
        if isinstance(funcion, ast.Attribute) and funcion.attr in ("gcd", "lcm"):
            if isinstance(funcion.value, ast.Name) and funcion.value.id == "math":
                problemas.append("math.%s en la línea %d" % (funcion.attr, nodo.lineno))
    return problemas


@pytest.mark.parametrize("ruta", ARCHIVOS_SRC, ids=nombre_corto)
def test_r1_nada_prohibido_en_src(ruta):
    """r1, ni imports ni llamadas prohibidas en src"""
    arbol = ast.parse(ruta.read_text(encoding="utf-8"))
    importados = {m.split(".")[0] for m in modulos_importados(arbol)}
    assert not importados & MODULOS_PROHIBIDOS, importados & MODULOS_PROHIBIDOS
    for nodo in ast.walk(arbol):
        if isinstance(nodo, ast.ImportFrom) and nodo.module == "math":
            assert not {a.name for a in nodo.names} & {"gcd", "lcm"}
    assert llamadas_prohibidas(arbol) == []


@pytest.mark.parametrize("ruta", ARCHIVOS_SRC, ids=nombre_corto)
def test_r1_ni_siquiera_en_comentarios(ruta):
    """r1, los comentarios y docstrings tampoco nombran las funciones prohibidas"""
    texto = ruta.read_text(encoding="utf-8")
    textos = comentarios(texto) + [d for _, d in docstrings(ast.parse(texto)) if d]
    prohibido = re.compile(r"hashlib|gmpy2|sympy|pycryptodome|math\.gcd|math\.lcm|(?<![\w.])pow\(")
    for contenido in textos:
        assert not prohibido.search(contenido), contenido


def capa_de(ruta):
    """nombre de la capa de un archivo dentro de evote, o vacío"""
    partes = ruta.relative_to(SRC).parts
    return partes[1] if len(partes) > 2 and partes[0] == "evote" else ""


@pytest.mark.parametrize("ruta", ARCHIVOS_SRC, ids=nombre_corto)
def test_r5_dependencias_entre_capas(ruta):
    """crypto no importa core, db ni web, core no importa web, y web no importa crypto"""
    capa = capa_de(ruta)
    arbol = ast.parse(ruta.read_text(encoding="utf-8"))
    modulos = modulos_importados(arbol)
    prohibidos = {"crypto": ("evote.core", "evote.web", "evote.db"), "core": ("evote.web",), "db": ("evote.web",), "web": ("evote.crypto",)}
    for modulo in modulos:
        for prefijo in prohibidos.get(capa, ()):
            assert not modulo.startswith(prefijo), "%s importa %s" % (nombre_corto(ruta), modulo)


def test_web_no_usa_flask_session():
    """la sesión es nuestro token hmac, no flask.session ni flash"""
    for ruta in archivos_python([SRC / "evote" / "web"]):
        arbol = ast.parse(ruta.read_text(encoding="utf-8"))
        for nodo in ast.walk(arbol):
            if isinstance(nodo, ast.ImportFrom) and nodo.module == "flask":
                assert not {a.name for a in nodo.names} & {"session", "flash"}, nombre_corto(ruta)


def comentarios(texto):
    """textos de los comentarios de línea, sin el # y sin la primera línea de shebang"""
    resultado = []
    for token in tokenize.generate_tokens(io.StringIO(texto).readline):
        if token.type == tokenize.COMMENT and not token.string.startswith("#!"):
            resultado.append(token.string[1:].strip())
    return resultado


def docstrings(arbol):
    """pares nombre y docstring de módulo, clases y funciones, con los espacios recortados"""
    resultado = []
    for nodo in ast.walk(arbol):
        if isinstance(nodo, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)):
            doc = ast.get_docstring(nodo, clean=True)
            resultado.append((getattr(nodo, "name", "módulo"), doc))
    return resultado


@pytest.mark.parametrize("ruta", ARCHIVOS_ESTILO, ids=nombre_corto)
def test_r9_comentarios_en_minuscula_y_sin_punto(ruta):
    """ningún comentario empieza con mayúscula ni termina en punto"""
    for contenido in comentarios(ruta.read_text(encoding="utf-8")):
        if not contenido:
            continue
        assert not contenido[0].isupper(), "empieza con mayúscula: %s" % contenido
        assert not contenido.endswith("."), "termina en punto: %s" % contenido


@pytest.mark.parametrize("ruta", ARCHIVOS_ESTILO, ids=nombre_corto)
def test_r9_docstrings_en_minuscula_y_sin_punto(ruta):
    """todo docstring existe, empieza en minúscula y no termina en punto"""
    for nombre, doc in docstrings(ast.parse(ruta.read_text(encoding="utf-8"))):
        assert doc, "falta el docstring de %s" % nombre
        assert not doc[0].isupper(), "%s empieza con mayúscula" % nombre
        assert not doc.endswith("."), "%s termina en punto" % nombre


@pytest.mark.parametrize("ruta", ARCHIVOS_ESTILO, ids=nombre_corto)
def test_r4_docstring_de_modulo_con_cuatro_secciones(ruta):
    """el docstring del módulo trae las cuatro secciones obligatorias"""
    doc = ast.get_docstring(ast.parse(ruta.read_text(encoding="utf-8"))) or ""
    for seccion in SECCIONES_DOCSTRING:
        assert seccion in doc, "falta %s en %s" % (seccion, nombre_corto(ruta))


@pytest.mark.parametrize("ruta", ARCHIVOS_SRC, ids=nombre_corto)
def test_funciones_cortas(ruta):
    """ninguna función de src supera 40 líneas, salvo los manejadores de plantillas largas"""
    for nodo in ast.walk(ast.parse(ruta.read_text(encoding="utf-8"))):
        if isinstance(nodo, ast.FunctionDef):
            assert nodo.end_lineno - nodo.lineno + 1 <= 40, "%s tiene más de 40 líneas" % nodo.name


def test_gitignore_protege_datos_y_secretos():
    """el .gitignore incluye las entradas obligatorias de r6"""
    entradas = (RAIZ / ".gitignore").read_text().split()
    for esperada in ("data/", ".env", "*.db", "__pycache__/", ".venv/", "dist/"):
        assert esperada in entradas


def test_regla_de_cursor_es_corta():
    """la regla local existe, es permanente y tiene menos de 40 líneas de cuerpo"""
    ruta = RAIZ / ".cursor" / "rules" / "evote.mdc"
    if not ruta.exists():
        pytest.skip("la regla local no se versiona")
    texto = ruta.read_text(encoding="utf-8")
    assert "alwaysApply: true" in texto
    assert len(texto.split("\n")) < 40


def test_git_sin_autores_ajenos_ni_trailers():
    """todos los commits son de gadrilee y ningún mensaje tiene trailers ni menciones a ia"""
    if shutil.which("git") is None or not (RAIZ / ".git").exists():
        pytest.skip("no hay repositorio git")
    salida = subprocess.run(
        ["git", "log", "--format=%an <%ae>|%cn <%ce>%n%B%n=FIN="], cwd=str(RAIZ), capture_output=True, text=True
    )
    if salida.returncode != 0 or not salida.stdout.strip():
        pytest.skip("el repositorio no tiene commits")
    autores = {linea for linea in salida.stdout.split("\n") if "<" in linea and "|" in linea}
    assert autores == {"gadrilee <gadriel.sandovalc@gmail.com>|gadrilee <gadriel.sandovalc@gmail.com>"}
    for prohibido in ("Co-authored-by", "Signed-off-by", "Generated", "Cursor"):
        assert prohibido not in salida.stdout, prohibido
