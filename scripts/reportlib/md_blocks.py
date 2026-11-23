"""convierte markdown de las secciones en una lista de bloques

qué hace: reconoce encabezados, párrafos, listas, tablas, código, imágenes, ecuaciones y directivas
matemática: ninguna, las ecuaciones se guardan como texto latex sin interpretar
cómo se prueba: scripts/build_report.py procesa todas las secciones, y un error de formato falla el build
qué decir en la defensa: un bloque es una tupla simple, así el escritor de docx no necesita saber de markdown
"""
import re

RE_ENCABEZADO = re.compile(r"^(#{1,3})\s+(.*\S)\s*$")
RE_IMAGEN = re.compile(r"^!\[([^\]]*)\]\(([^)]+)\)\s*$")
RE_DIRECTIVA = re.compile(r"^\{\{(\w+)(?::(.*))?\}\}\s*$")
RE_VINETA = re.compile(r"^[-*]\s+(.*)$")
RE_NUMERADA = re.compile(r"^(\d+)[.)]\s+(.*)$")


def _leer_tabla(lineas, i):
    """lee las líneas consecutivas con tuberías y devuelve filas y la nueva posición
    descarta la fila separadora de guiones"""
    filas = []
    while i < len(lineas) and lineas[i].lstrip().startswith("|"):
        crudo = lineas[i].strip().strip("|")
        celdas = [c.strip() for c in crudo.split("|")]
        if not all(re.fullmatch(r":?-{2,}:?", c) for c in celdas):
            filas.append(celdas)
        i += 1
    return filas, i


def _leer_codigo(lineas, i):
    """lee un bloque entre cercas de tres comillas invertidas"""
    lenguaje = lineas[i].strip()[3:].strip()
    i += 1
    cuerpo = []
    while i < len(lineas) and not lineas[i].strip().startswith("```"):
        cuerpo.append(lineas[i])
        i += 1
    return ("code", lenguaje, "\n".join(cuerpo)), i + 1


def _leer_ecuacion(lineas, i):
    """lee una ecuación entre dos líneas de dólares dobles, o en una sola línea"""
    primera = lineas[i].strip()
    if primera.endswith("$$") and len(primera) > 4:
        return ("equation", primera[2:-2].strip()), i + 1
    cuerpo = []
    i += 1
    while i < len(lineas) and lineas[i].strip() != "$$":
        cuerpo.append(lineas[i].strip())
        i += 1
    return ("equation", " ".join(cuerpo)), i + 1


def _leer_lista(lineas, i, patron, tipo):
    """lee elementos consecutivos de una lista, las líneas con sangría continúan el elemento"""
    items = []
    while i < len(lineas):
        coincide = patron.match(lineas[i])
        if coincide:
            items.append(coincide.group(coincide.lastindex).strip())
        elif lineas[i].startswith("  ") and lineas[i].strip() and items:
            items[-1] += " " + lineas[i].strip()
        else:
            break
        i += 1
    return (tipo, items), i


def _es_inicio_especial(linea):
    """verdadero si la línea empieza algo que no es parte de un párrafo"""
    texto = linea.strip()
    return (
        not texto
        or texto.startswith(("```", "$$", "|", "{{", "!["))
        or RE_ENCABEZADO.match(texto) is not None
        or RE_VINETA.match(texto) is not None
        or RE_NUMERADA.match(texto) is not None
    )


def _leer_parrafo(lineas, i):
    """une las líneas seguidas de un párrafo en un solo texto"""
    partes = []
    while i < len(lineas) and not _es_inicio_especial(lineas[i]):
        partes.append(lineas[i].strip())
        i += 1
    return ("para", " ".join(partes)), i


def parse_markdown(texto):
    """devuelve la lista de bloques del texto
    una línea que empieza con Tabla: antes de una tabla se vuelve su título"""
    lineas = texto.split("\n")
    bloques = []
    i = 0
    while i < len(lineas):
        linea = lineas[i]
        actual = linea.strip()
        if not actual:
            i += 1
        elif actual.startswith("```"):
            bloque, i = _leer_codigo(lineas, i)
            bloques.append(bloque)
        elif actual.startswith("$$"):
            bloque, i = _leer_ecuacion(lineas, i)
            bloques.append(bloque)
        elif actual.startswith("|"):
            filas, i = _leer_tabla(lineas, i)
            titulo = ""
            if bloques and bloques[-1][0] == "para" and bloques[-1][1].startswith("Tabla:"):
                titulo = bloques.pop()[1][len("Tabla:"):].strip()
            bloques.append(("table", titulo, filas))
        elif RE_ENCABEZADO.match(actual):
            nivel, titulo = RE_ENCABEZADO.match(actual).groups()
            bloques.append(("heading", len(nivel), titulo))
            i += 1
        elif RE_IMAGEN.match(actual):
            alt, ruta = RE_IMAGEN.match(actual).groups()
            bloques.append(("image", re.sub(r"^Figura:\s*", "", alt), ruta))
            i += 1
        elif RE_DIRECTIVA.match(actual):
            nombre, argumento = RE_DIRECTIVA.match(actual).groups()
            bloques.append(("directive", nombre, (argumento or "").strip()))
            i += 1
        elif RE_VINETA.match(actual):
            bloque, i = _leer_lista(lineas, i, RE_VINETA, "bullets")
            bloques.append(bloque)
        elif RE_NUMERADA.match(actual):
            bloque, i = _leer_lista(lineas, i, RE_NUMERADA, "numbered")
            bloques.append(bloque)
        else:
            bloque, i = _leer_parrafo(lineas, i)
            bloques.append(bloque)
    return bloques
