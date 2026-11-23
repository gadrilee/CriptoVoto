"""exporta los diagramas mermaid de docs/diagramas a png y svg

qué hace: genera el diagrama entidad relación desde schema.sql y llama a mermaid cli con npx para cada .mmd
matemática: ninguna, solo documentación
cómo se prueba: se ejecuta a mano y build_report.py exige que existan los 11 png
qué decir en la defensa: los diagramas son texto versionado, se regeneran con un comando y no son capturas manuales
"""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
CARPETA = RAIZ / "docs" / "diagramas"
ESQUEMA = RAIZ / "src" / "evote" / "db" / "schema.sql"
ESPERADOS = 11


def generar_er_desde_esquema():
    """lee schema.sql y escribe 09_er_bd.mmd con tablas, columnas y relaciones"""
    texto = ESQUEMA.read_text(encoding="utf-8")
    texto = re.sub(r"--.*", "", texto)
    tablas = re.findall(r"CREATE TABLE IF NOT EXISTS (\w+) \((.*?)\n\);", texto, re.S)
    lineas = ["erDiagram"]
    relaciones = []
    for nombre, cuerpo in tablas:
        lineas.append("    %s {" % nombre)
        for definicion in [d.strip() for d in cuerpo.split("\n") if d.strip()]:
            definicion = definicion.rstrip(",")
            if definicion.startswith("UNIQUE"):
                continue
            partes = definicion.split()
            columna, tipo = partes[0], partes[1].lower()
            marca = " PK" if "PRIMARY KEY" in definicion else ""
            referencia = re.search(r"REFERENCES (\w+)", definicion)
            if referencia:
                marca = " FK"
                relaciones.append((referencia.group(1), nombre, columna))
            lineas.append("        %s %s%s" % (tipo, columna, marca))
        lineas.append("    }")
    for padre, hijo, columna in relaciones:
        lineas.append('    %s ||--o{ %s : "%s"' % (padre, hijo, columna))
    (CARPETA / "09_er_bd.mmd").write_text("\n".join(lineas) + "\n", encoding="utf-8")


def buscar_navegador():
    """ruta de chrome o chromium para puppeteer, o None si puppeteer trae el suyo"""
    if os.environ.get("PUPPETEER_EXECUTABLE_PATH"):
        return os.environ["PUPPETEER_EXECUTABLE_PATH"]
    for nombre in ("google-chrome", "chromium", "chromium-browser", "chrome"):
        ruta = shutil.which(nombre)
        if ruta:
            return ruta
    return None


def exigir_herramientas():
    """falla con instrucciones claras si falta node o npx"""
    if shutil.which("npx") is None:
        sys.exit(
            "falta node.js, instálelo desde https://nodejs.org o con su gestor de paquetes "
            "y vuelva a ejecutar, también se necesita chrome o chromium para dibujar"
        )


def renderizar(fuente, formato, config_puppeteer):
    """ejecuta mermaid cli para un archivo y un formato, devuelve el código de salida"""
    salida = CARPETA / formato / (fuente.stem + "." + formato)
    salida.parent.mkdir(parents=True, exist_ok=True)
    comando = ["npx", "-y", "@mermaid-js/mermaid-cli", "-i", str(fuente), "-o", str(salida),
               "-b", "white", "-s", "2", "-p", config_puppeteer]
    return subprocess.run(comando, capture_output=True, text=True), salida


def main():
    """genera el diagrama er, exporta todo y verifica que estén los 11 diagramas"""
    exigir_herramientas()
    generar_er_desde_esquema()
    configuracion = {"args": ["--no-sandbox", "--disable-setuid-sandbox"]}
    navegador = buscar_navegador()
    if navegador:
        configuracion["executablePath"] = navegador
    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as archivo:
        json.dump(configuracion, archivo)
    fuentes = sorted(CARPETA.glob("*.mmd"))
    errores = []
    for fuente in fuentes:
        for formato in ("png", "svg"):
            resultado, salida = renderizar(fuente, formato, archivo.name)
            if resultado.returncode != 0 or not salida.exists():
                errores.append("%s a %s: %s" % (fuente.name, formato, resultado.stderr.strip()[-400:]))
            else:
                print("ok", salida.relative_to(RAIZ))
    os.unlink(archivo.name)
    if errores or len(fuentes) < ESPERADOS:
        sys.exit("fallaron diagramas, revise que node, npx y chrome o chromium estén instalados\n" + "\n".join(errores))
    print("%d diagramas exportados a png y svg" % len(fuentes))


if __name__ == "__main__":
    main()
