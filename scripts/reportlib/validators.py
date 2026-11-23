"""validaciones del informe antes de maquetarlo

qué hace: revisa orden de secciones, largo del resumen y abstract, palabras clave, citas y marcadores pendientes
matemática: ninguna, solo cuenta palabras y compara textos
cómo se prueba: scripts/build_report.py las ejecuta y se detiene con un mensaje claro si algo falla
qué decir en la defensa: el build no deja pasar un informe con citas sin referencia ni resúmenes fuera de rango
"""
import re
import unicodedata

SECCIONES = [
    ("02_resumen.md", ("Resumen",)),
    ("03_introduccion.md", ("Introducción",)),
    ("04_marco_teorico.md", ("Marco teórico",)),
    ("05_arquitectura.md", ("Arquitectura",)),
    ("06_implementacion.md", ("Guía de implementación",)),
    ("07_pruebas.md", ("Casos de prueba",)),
    ("08_conclusiones.md", ("Conclusiones",)),
    ("09_referencias.md", ("Referencias",)),
]
RE_PARENTESIS = re.compile(r"\(([A-ZÁÉÍÓÚÑ][^()]*?\d{4}[a-z]?)\)")
RE_CITA = re.compile(r"^(.+?),\s*(\d{4})[a-z]?$")
ABREVIATURAS = {"NIST": "National Institute of Standards and Technology"}


class ErrorInforme(Exception):
    """el informe no cumple una validación, el mensaje dice qué corregir"""


def _sin_acentos(texto):
    """minúsculas sin tildes, sirve para comparar y ordenar"""
    normal = unicodedata.normalize("NFD", texto)
    return "".join(c for c in normal if unicodedata.category(c) != "Mn").lower()


def contar_palabras(texto):
    """cuenta palabras separadas por espacios"""
    return len(texto.split())


def validar_orden(bloques_por_archivo):
    """cada archivo debe existir y empezar con el título de su sección"""
    for nombre, titulos in SECCIONES:
        bloques = bloques_por_archivo.get(nombre)
        if not bloques:
            raise ErrorInforme("falta la sección %s" % nombre)
        primero = next((b for b in bloques if b[0] == "heading"), None)
        if primero is None or primero[1] != 1 or not primero[2].startswith(titulos):
            raise ErrorInforme("%s debe empezar con el título de nivel 1 %s" % (nombre, " o ".join(titulos)))


def _partes_resumen(bloques):
    """separa el texto de Resumen y de Abstract, y sus palabras clave"""
    partes, actual = {}, None
    for bloque in bloques:
        if bloque[0] == "heading" and bloque[1] == 1:
            actual = bloque[2]
            partes[actual] = {"texto": [], "claves": ""}
        elif actual and bloque[0] == "para":
            if bloque[1].startswith(("**Palabras clave", "**Keywords")):
                partes[actual]["claves"] = bloque[1]
            else:
                partes[actual]["texto"].append(bloque[1])
    return partes


def validar_resumen(bloques):
    """resumen y abstract entre 150 y 250 palabras y con palabras clave"""
    partes = _partes_resumen(bloques)
    for titulo, etiqueta in (("Resumen", "Palabras clave"), ("Abstract", "Keywords")):
        if titulo not in partes:
            raise ErrorInforme("02_resumen.md debe tener la sección %s" % titulo)
        palabras = contar_palabras(" ".join(partes[titulo]["texto"]))
        if not 150 <= palabras <= 250:
            raise ErrorInforme("%s tiene %d palabras y debe tener entre 150 y 250" % (titulo, palabras))
        if etiqueta not in partes[titulo]["claves"]:
            raise ErrorInforme("%s necesita una línea de %s" % (titulo, etiqueta))


def _texto_plano(bloques):
    """concatena el texto de párrafos, listas y tablas para buscar citas"""
    partes = []
    for bloque in bloques:
        if bloque[0] == "para":
            partes.append(bloque[1])
        elif bloque[0] in ("bullets", "numbered"):
            partes.extend(bloque[1])
        elif bloque[0] == "table":
            partes.extend(c for fila in bloque[2] for c in fila)
    return "\n".join(partes)


def _clave_de_cita(cita):
    """apellido o sigla del primer autor de una cita en texto"""
    primero = cita.split("[")[0]
    primero = re.split(r"\s+(?:y|et al\.?|&)\s*|,", primero)[0].strip()
    return ABREVIATURAS.get(primero, primero)


def _comprobar_cita(autores, anio, referencias):
    """una cita debe tener una referencia que empiece con el primer autor y contenga el año"""
    clave = _sin_acentos(_clave_de_cita(autores))
    if not any(_sin_acentos(r).startswith(clave) and anio in r[:400] for r in referencias):
        raise ErrorInforme("la cita (%s, %s) no tiene entrada en las referencias" % (autores, anio))


def validar_citas(bloques_por_archivo):
    """toda cita con autor y año del texto debe tener una entrada de referencias"""
    referencias = [b[1] for b in bloques_por_archivo["09_referencias.md"] if b[0] == "para"]
    texto = "\n".join(_texto_plano(b) for n, b in bloques_por_archivo.items() if n != "09_referencias.md")
    for parentesis in RE_PARENTESIS.findall(texto):
        # varias citas juntas se separan con punto y coma
        for cita in parentesis.split(";"):
            coincide = RE_CITA.match(cita.strip())
            if coincide:
                _comprobar_cita(coincide.group(1), coincide.group(2), referencias)


def validar_orden_referencias(bloques_por_archivo):
    """las referencias deben estar en orden alfabético"""
    entradas = [re.sub(r"[^a-z0-9]", "", _sin_acentos(b[1])) for b in bloques_por_archivo["09_referencias.md"] if b[0] == "para"]
    if entradas != sorted(entradas):
        raise ErrorInforme("las referencias no están en orden alfabético")


def avisar_marcadores(meta):
    """devuelve avisos por cada marcador pendiente en meta.json"""
    avisos = []
    for clave, valor in meta.items():
        textos = [valor] if isinstance(valor, str) else [str(v) for persona in valor for v in persona.values()] if isinstance(valor, list) else []
        if any("[Completar" in t for t in textos):
            avisos.append("meta.json tiene pendiente: %s" % clave)
    return avisos
