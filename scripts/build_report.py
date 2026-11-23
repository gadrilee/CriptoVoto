"""genera el informe técnico en docx y pdf desde los markdown de docs/informe/secciones

qué hace: valida las secciones, resuelve directivas, maqueta en apa 7, exporta a pdf y valida el pdf
matemática: ninguna, usa los resultados reales de pytest y del benchmark
cómo se prueba: el propio script falla con un mensaje claro si algo no cumple
qué decir en la defensa: el informe se regenera con un comando y sus cifras salen de ejecuciones reales
"""
import argparse
import json
import shutil
import subprocess
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "src"))
sys.path.insert(0, str(RAIZ / "scripts"))

from evote import config  # noqa: E402
from reportlib import directives, validators  # noqa: E402
from reportlib.docx_writer import InformeWriter  # noqa: E402
from reportlib.md_blocks import parse_markdown  # noqa: E402

SECCIONES = RAIZ / "docs" / "informe" / "secciones"
SALIDA = RAIZ / "docs" / "informe" / "salida"
META = RAIZ / "docs" / "meta.json"


def cargar_meta():
    """lee docs/meta.json"""
    return json.loads(META.read_text(encoding="utf-8"))


def expandir_directivas(bloques, usar_cache):
    """reemplaza cada bloque directive por los bloques que produce"""
    resultado = []
    for bloque in bloques:
        if bloque[0] == "directive":
            resultado.extend(directives.resolver_directiva(RAIZ, bloque[1], bloque[2], usar_cache))
        else:
            resultado.append(bloque)
    return resultado


def cargar_secciones(usar_cache):
    """parsea los 8 archivos de sección y devuelve sus bloques, con directivas resueltas"""
    crudos = {}
    for nombre, _ in validators.SECCIONES:
        ruta = SECCIONES / nombre
        crudos[nombre] = parse_markdown(ruta.read_text(encoding="utf-8")) if ruta.exists() else None
    validators.validar_orden(crudos)
    validators.validar_resumen(crudos["02_resumen.md"])
    validators.validar_citas(crudos)
    validators.validar_orden_referencias(crudos)
    return {nombre: expandir_directivas(bloques, usar_cache) for nombre, bloques in crudos.items()}


def escribir_pdf_desde_docx(docx, pdf):
    """exporta con libreoffice y uno, falla con instrucciones si no se puede"""
    if shutil.which("soffice") is None:
        sys.exit(
            "falta libreoffice, instálelo con: sudo apt-get install -y libreoffice-writer, "
            "brew install --cask libreoffice o winget install TheDocumentFoundation.LibreOffice, "
            "o abra el docx en word, actualice los índices con clic derecho y Actualizar campo, y use Guardar como PDF"
        )
    candidatos = [sys.executable, "/usr/bin/python3", "/usr/local/bin/python3", "/usr/lib/libreoffice/program/python"]
    for python in candidatos:
        prueba = subprocess.run([python, "-c", "import uno"], capture_output=True)
        if prueba.returncode == 0:
            ejecucion = subprocess.run([python, str(RAIZ / "scripts" / "docx_to_pdf.py"), str(docx), str(pdf)], capture_output=True, text=True)
            if ejecucion.returncode != 0:
                sys.exit("falló la exportación a pdf: " + ejecucion.stderr[-600:])
            return
    sys.exit("ningún python tiene el módulo uno, instale python3-uno, por ejemplo: sudo apt-get install -y python3-uno")


def validar_pdf(pdf, minimo_paginas, textos_obligatorios):
    """el pdf debe existir, tener páginas suficientes y los índices llenos"""
    if not Path(pdf).exists():
        sys.exit("no se generó el pdf %s" % pdf)
    if shutil.which("pdftotext") is None:
        print("aviso: pdftotext no está instalado, se omite la validación del contenido del pdf")
        return
    texto = subprocess.run(["pdftotext", "-layout", str(pdf), "-"], capture_output=True, text=True).stdout
    paginas = texto.count("\f")
    if paginas < minimo_paginas:
        sys.exit("el pdf tiene %d páginas y se esperaban más de %d" % (paginas, minimo_paginas))
    for fragmento, veces in textos_obligatorios:
        if texto.count(fragmento) < veces:
            sys.exit("el índice parece vacío, %r aparece menos de %d veces en el pdf" % (fragmento, veces))
    print("pdf válido: %d páginas, índices con contenido" % paginas)


def construir_informe(usar_cache, solo_docx):
    """arma el informe completo"""
    meta = cargar_meta()
    for aviso in validators.avisar_marcadores(meta):
        print("aviso:", aviso)
    secciones = cargar_secciones(usar_cache)
    escritor = InformeWriter(RAIZ, config.LOGO_FICCT, config.LOGO_UAGRM)
    escritor.configurar_encabezado_y_pie()
    escritor.agregar_portada(meta)
    escritor.escribir_bloques(secciones["02_resumen.md"])
    escritor.agregar_indices()
    for nombre, _ in validators.SECCIONES[1:-1]:
        escritor.escribir_bloques(secciones[nombre])
    escritor.escribir_bloques(secciones["09_referencias.md"], referencias=True)
    base = "PROYECTO2_Grupo%s_Informe" % meta["grupo"]
    docx = SALIDA / (base + ".docx")
    escritor.guardar(docx)
    registrar_capturas(escritor.capturas)
    print("docx generado:", docx.relative_to(RAIZ))
    if solo_docx:
        return
    pdf = SALIDA / (base + ".pdf")
    escribir_pdf_desde_docx(docx, pdf)
    validar_pdf(pdf, 10, [("Marco teórico", 2), ("Figura 1", 2), ("Tabla 1", 2)])
    shutil.copyfile(pdf, RAIZ / (base + ".pdf"))
    print("pdf copiado a la raíz:", base + ".pdf")


def registrar_capturas(capturas):
    """escribe la lista de capturas que los estudiantes deben tomar"""
    lineas = ["# capturas pendientes", "", "tomar cada captura de la propia ejecución y reemplazar el recuadro gris del informe", ""]
    lineas += ["- [ ] %s" % c for c in capturas]
    (RAIZ / "docs" / "CAPTURAS_PENDIENTES.md").write_text("\n".join(lineas) + "\n", encoding="utf-8")


def construir_manual():
    """convierte MANUAL_DESPLIEGUE.md en docx y pdf con el mismo pipeline"""
    meta = cargar_meta()
    texto = (RAIZ / "MANUAL_DESPLIEGUE.md").read_text(encoding="utf-8")
    bloques = expandir_directivas(parse_markdown(texto), True)
    escritor = InformeWriter(RAIZ, config.LOGO_FICCT, config.LOGO_UAGRM)
    escritor.salto_en_h1 = False
    escritor.configurar_encabezado_y_pie()
    escritor.portada_manual(meta, "Manual de despliegue y usuario")
    escritor.agregar_indices(completo=False)
    escritor.escribir_bloques(bloques)
    docx = SALIDA / "MANUAL_DESPLIEGUE.docx"
    escritor.guardar(docx)
    escribir_pdf_desde_docx(docx, SALIDA / "MANUAL_DESPLIEGUE.pdf")
    validar_pdf(SALIDA / "MANUAL_DESPLIEGUE.pdf", 5, [("Requisitos", 2)])
    shutil.copyfile(SALIDA / "MANUAL_DESPLIEGUE.pdf", RAIZ / "MANUAL_DESPLIEGUE.pdf")
    print("pdf copiado a la raíz: MANUAL_DESPLIEGUE.pdf")


def main():
    """punto de entrada con opciones para saltar pytest, solo docx y el manual"""
    parser = argparse.ArgumentParser(description="genera informe y manual")
    parser.add_argument("--sin-pytest", action="store_true", help="reutiliza el último resumen de pytest")
    parser.add_argument("--solo-docx", action="store_true", help="no exporta el pdf")
    parser.add_argument("--manual", action="store_true", help="genera MANUAL_DESPLIEGUE.pdf en vez del informe")
    args = parser.parse_args()
    try:
        if args.manual:
            construir_manual()
        else:
            construir_informe(args.sin_pytest, args.solo_docx)
    except (validators.ErrorInforme, ValueError, FileNotFoundError, RuntimeError) as error:
        sys.exit("error al construir: %s" % error)


if __name__ == "__main__":
    main()
