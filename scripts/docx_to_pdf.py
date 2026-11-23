"""convierte un docx a pdf con libreoffice y actualiza todos los índices

qué hace: abre el docx con uno, actualiza índices y campos y exporta con writer_pdf_Export
matemática: ninguna, solo automatización de documentos
cómo se prueba: scripts/build_report.py lo ejecuta y valida el pdf resultante
qué decir en la defensa: soffice convert-to no actualiza el índice, por eso se usa uno para refrescarlo antes de exportar
"""
import os
import subprocess
import sys
import time
from pathlib import Path

PUERTO = 2002


def _iniciar_soffice(perfil):
    """arranca libreoffice sin interfaz escuchando en un socket local"""
    comando = [
        "soffice", "--headless", "--invisible", "--norestore", "--nologo",
        "--accept=socket,host=localhost,port=%d;urp;" % PUERTO,
        "-env:UserInstallation=file://%s" % perfil,
    ]
    return subprocess.Popen(comando, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def _conectar():
    """espera hasta 90 segundos a que libreoffice acepte conexiones y devuelve el escritorio"""
    import uno

    local = uno.getComponentContext()
    resolutor = local.ServiceManager.createInstanceWithContext("com.sun.star.bridge.UnoUrlResolver", local)
    limite = time.time() + 90
    while time.time() < limite:
        try:
            contexto = resolutor.resolve("uno:socket,host=localhost,port=%d;urp;StarOffice.ComponentContext" % PUERTO)
            return contexto.ServiceManager.createInstanceWithContext("com.sun.star.frame.Desktop", contexto)
        except Exception:
            time.sleep(1)
    raise RuntimeError("libreoffice no respondió a tiempo")


def _propiedad(nombre, valor):
    """crea una propiedad uno nombre y valor"""
    from com.sun.star.beans import PropertyValue

    p = PropertyValue()
    p.Name, p.Value = nombre, valor
    return p


def convertir(docx, pdf):
    """abre el docx, actualiza índices dos veces y exporta a pdf"""
    import uno

    perfil = "/tmp/evote_libreoffice_perfil"
    proceso = _iniciar_soffice(perfil)
    try:
        escritorio = _conectar()
        documento = escritorio.loadComponentFromURL(uno.systemPathToFileUrl(os.path.abspath(docx)), "_blank", 0, (_propiedad("Hidden", True),))
        # dos pasadas, porque llenar el índice de figuras cambia los números de página del contenido
        for _ in range(2):
            documento.refresh()
            indices = documento.getDocumentIndexes()
            for i in range(indices.getCount()):
                indices.getByIndex(i).update()
        url = uno.systemPathToFileUrl(os.path.abspath(pdf))
        documento.storeToURL(url, (_propiedad("FilterName", "writer_pdf_Export"),))
        # se guarda también el docx ya con los índices llenos
        destino_docx = uno.systemPathToFileUrl(os.path.abspath(docx))
        documento.storeToURL(destino_docx, (_propiedad("FilterName", "MS Word 2007 XML"),))
        documento.close(True)
        try:
            escritorio.terminate()
        except Exception:
            pass
    finally:
        proceso.terminate()
        try:
            proceso.wait(timeout=20)
        except subprocess.TimeoutExpired:
            proceso.kill()


def main():
    """uso: python3 docx_to_pdf.py entrada.docx salida.pdf, con un python que tenga el módulo uno"""
    if len(sys.argv) != 3:
        sys.exit("uso: docx_to_pdf.py entrada.docx salida.pdf")
    Path(sys.argv[2]).parent.mkdir(parents=True, exist_ok=True)
    convertir(sys.argv[1], sys.argv[2])
    print("pdf exportado a", sys.argv[2])


if __name__ == "__main__":
    main()
