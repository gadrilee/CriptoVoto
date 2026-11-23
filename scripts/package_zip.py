"""arma el zip de entrega PROYECTO2_GrupoXX.zip

qué hace: reúne código, pruebas, documentación, despliegue y los dos pdf, y excluye datos, claves y entornos
matemática: ninguna, solo empaquetado
cómo se prueba: falla si falta algún pdf, y tests o el propio script permiten abrir el zip y listar su contenido
qué decir en la defensa: el zip nunca lleva data, claves privadas, bases de datos ni el archivo env
"""
import json
import sys
import zipfile
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]

INCLUIR = [
    "src", "tests", "scripts", "docs", "Resources", "deploy",
    "Dockerfile", "docker-compose.yml", ".env.example", ".dockerignore", ".gitignore", "pytest.ini", "pyproject.toml",
    ".cursor", "README.md", "MANUAL_DESPLIEGUE.md", "MANUAL_DESPLIEGUE.pdf", "requirements.txt",
]
PARTES_EXCLUIDAS = {"data", ".git", ".venv", "__pycache__", "node_modules", "dist", ".pytest_cache", "ecuaciones"}
SUFIJOS_EXCLUIDOS = (".db", ".pyc", ".xml", ".docx", ".zip")
NOMBRES_EXCLUIDOS = {".env", "ficct.png", "uagrm.jpeg", ".secret"}


def pdfs_obligatorios(grupo):
    """los dos pdf que deben existir antes de empaquetar"""
    return [RAIZ / "MANUAL_DESPLIEGUE.pdf", RAIZ / ("PROYECTO2_Grupo%s_Informe.pdf" % grupo)]


def debe_excluirse(ruta):
    """verdadero si el archivo es un dato, una clave, una caché o un entorno que no se entrega"""
    relativa = ruta.relative_to(RAIZ)
    if set(relativa.parts) & PARTES_EXCLUIDAS:
        return True
    if relativa.name in NOMBRES_EXCLUIDOS and "Resources" not in relativa.parts:
        return True
    if relativa.name.endswith(SUFIJOS_EXCLUIDOS) or relativa.parts[-2:-1] == ("keys",):
        return True
    return any(parte.endswith(".egg-info") for parte in relativa.parts)


def archivos_a_incluir(grupo):
    """lista ordenada de archivos que entran al zip, el informe pdf va en la raíz del zip"""
    archivos = []
    for nombre in INCLUIR:
        ruta = RAIZ / nombre
        candidatos = sorted(ruta.rglob("*")) if ruta.is_dir() else [ruta]
        archivos += [p for p in candidatos if p.is_file() and not debe_excluirse(p)]
    archivos.append(RAIZ / ("PROYECTO2_Grupo%s_Informe.pdf" % grupo))
    return archivos


def main():
    """comprueba los pdf, escribe el zip en dist y muestra un resumen"""
    grupo = json.loads((RAIZ / "docs" / "meta.json").read_text(encoding="utf-8"))["grupo"]
    faltantes = [p.name for p in pdfs_obligatorios(grupo) if not p.exists()]
    if faltantes:
        sys.exit("faltan los pdf %s, ejecute python scripts/build_report.py y python scripts/build_report.py --manual" % ", ".join(faltantes))
    destino = RAIZ / "dist" / ("PROYECTO2_Grupo%s.zip" % grupo)
    destino.parent.mkdir(exist_ok=True)
    with zipfile.ZipFile(destino, "w", zipfile.ZIP_DEFLATED) as zip_salida:
        for archivo in archivos_a_incluir(grupo):
            zip_salida.write(archivo, archivo.relative_to(RAIZ).as_posix())
    with zipfile.ZipFile(destino) as zip_salida:
        nombres = zip_salida.namelist()
    print("zip creado: %s con %d archivos" % (destino.relative_to(RAIZ), len(nombres)))


if __name__ == "__main__":
    main()
