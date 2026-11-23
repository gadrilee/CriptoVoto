"""escritor de documentos word con formato apa 7

qué hace: crea estilos, carátula, encabezado, pie, índices y escribe cada bloque de markdown
matemática: las ecuaciones se dibujan con matplotlib.mathtext y se insertan como imagen numerada
cómo se prueba: scripts/build_report.py genera el docx y el pdf y valida su contenido
qué decir en la defensa: los títulos usan estilos reales de word, por eso el índice automático funciona
"""
import re
import tempfile
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
matplotlib.rcParams["mathtext.fontset"] = "stix"
import matplotlib.pyplot as plt  # noqa: E402
from docx import Document  # noqa: E402
from docx.enum.table import WD_TABLE_ALIGNMENT  # noqa: E402
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_TAB_ALIGNMENT  # noqa: E402
from docx.oxml import OxmlElement  # noqa: E402
from docx.oxml.ns import qn  # noqa: E402
from docx.shared import Cm, Pt, RGBColor  # noqa: E402
from PIL import Image  # noqa: E402

FUENTE = "Times New Roman"
FUENTE_CODIGO = "Courier New"
AZUL_PORTADA = RGBColor(0x44, 0x55, 0xE0)
GRIS_PORTADA = RGBColor(0x59, 0x59, 0x59)
ANCHO_TEXTO_CM = 16.51
RE_INLINE = re.compile(r"(\*\*.+?\*\*|\*[^*\s][^*]*?\*|`[^`]+`)")


def _fijar_fuente(fuente, nombre):
    """asigna la fuente a todos los alfabetos de word, no solo al latino"""
    fuente.name = nombre
    propiedades = fuente.element.get_or_add_rPr()
    rfonts = propiedades.find(qn("w:rFonts"))
    if rfonts is None:
        rfonts = OxmlElement("w:rFonts")
        propiedades.append(rfonts)
    for atributo in ("w:ascii", "w:hAnsi", "w:eastAsia", "w:cs"):
        rfonts.set(qn(atributo), nombre)
    # se quitan las fuentes de tema, si no word y libreoffice las prefieren sobre el nombre
    for atributo in ("w:asciiTheme", "w:hAnsiTheme", "w:eastAsiaTheme", "w:cstheme"):
        if rfonts.get(qn(atributo)) is not None:
            del rfonts.attrib[qn(atributo)]


def _agregar_campo(parrafo, instruccion, resultado, negrita=False, sucio=False):
    """inserta un campo de word con instrucción y un resultado provisional"""
    def run_con(elemento):
        """crea un run que contiene el elemento xml dado"""
        run = parrafo.add_run()
        run.bold = negrita
        run._r.append(elemento)
        return run

    inicio = OxmlElement("w:fldChar")
    inicio.set(qn("w:fldCharType"), "begin")
    if sucio:
        inicio.set(qn("w:dirty"), "true")
    run_con(inicio)
    instr = OxmlElement("w:instrText")
    instr.set(qn("xml:space"), "preserve")
    instr.text = " %s " % instruccion
    run_con(instr)
    separador = OxmlElement("w:fldChar")
    separador.set(qn("w:fldCharType"), "separate")
    run_con(separador)
    texto = parrafo.add_run(resultado)
    texto.bold = negrita
    fin = OxmlElement("w:fldChar")
    fin.set(qn("w:fldCharType"), "end")
    run_con(fin)


def _sombrear(parrafo, color_hex):
    """aplica un fondo de color al párrafo"""
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), color_hex)
    parrafo._p.get_or_add_pPr().append(shd)


def _borde_inferior(parrafo):
    """línea fina bajo el párrafo, se usa en el encabezado"""
    borde = OxmlElement("w:pBdr")
    linea = OxmlElement("w:bottom")
    for clave, valor in (("w:val", "single"), ("w:sz", "6"), ("w:space", "4"), ("w:color", "808080")):
        linea.set(qn(clave), valor)
    borde.append(linea)
    parrafo._p.get_or_add_pPr().append(borde)


def _bordes_tabla(tabla, apa=True):
    """tabla estilo apa, solo líneas horizontales arriba, abajo y bajo el encabezado"""
    propiedades = tabla._tbl.tblPr
    bordes = OxmlElement("w:tblBorders")
    for lado in ("top", "left", "bottom", "right", "insideH", "insideV"):
        elemento = OxmlElement("w:" + lado)
        visible = apa and lado in ("top", "bottom")
        elemento.set(qn("w:val"), "single" if visible else "nil")
        if visible:
            elemento.set(qn("w:sz"), "8")
            elemento.set(qn("w:color"), "000000")
        bordes.append(elemento)
    propiedades.append(bordes)


def _linea_bajo_fila(fila):
    """borde inferior en todas las celdas de una fila, separa el encabezado del cuerpo"""
    for celda in fila.cells:
        propiedades = celda._tc.get_or_add_tcPr()
        bordes = OxmlElement("w:tcBorders")
        inferior = OxmlElement("w:bottom")
        for clave, valor in (("w:val", "single"), ("w:sz", "6"), ("w:color", "000000")):
            inferior.set(qn(clave), valor)
        bordes.append(inferior)
        propiedades.append(bordes)


class InformeWriter:
    """construye el documento bloque por bloque y lleva los contadores de figuras, tablas y ecuaciones"""

    def __init__(self, raiz, logo_ficct, logo_uagrm, carpeta_temporal=None):
        """crea el documento con márgenes y estilos apa"""
        self.raiz = Path(raiz)
        self.logo_ficct, self.logo_uagrm = Path(logo_ficct), Path(logo_uagrm)
        self.doc = Document()
        self.figuras = self.tablas = self.ecuaciones = 0
        self.salto_en_h1 = True
        self.capturas = []
        self.temporal = Path(carpeta_temporal or tempfile.mkdtemp(prefix="evote_informe_"))
        self._configurar_pagina()
        self._configurar_estilos()
        self._activar_actualizacion_de_campos()

    def _configurar_pagina(self):
        """márgenes de 2.54 cm en todos los lados"""
        seccion = self.doc.sections[0]
        for lado in ("left_margin", "right_margin", "top_margin", "bottom_margin"):
            setattr(seccion, lado, Cm(2.54))

    def _configurar_estilos(self):
        """normal en times new roman 12 con interlineado 1.5, y títulos apa con estilos reales"""
        estilos = self.doc.styles
        normal = estilos["Normal"]
        _fijar_fuente(normal.font, FUENTE)
        normal.font.size = Pt(12)
        normal.font.color.rgb = RGBColor(0, 0, 0)
        normal.paragraph_format.line_spacing = 1.5
        normal.paragraph_format.space_after = Pt(0)
        normal.paragraph_format.space_before = Pt(0)
        niveles = {1: (WD_ALIGN_PARAGRAPH.CENTER, False), 2: (WD_ALIGN_PARAGRAPH.LEFT, False), 3: (WD_ALIGN_PARAGRAPH.LEFT, True)}
        for nivel, (alineacion, cursiva) in niveles.items():
            estilo = estilos["Heading %d" % nivel]
            _fijar_fuente(estilo.font, FUENTE)
            estilo.font.size = Pt(12)
            estilo.font.bold = True
            estilo.font.italic = cursiva
            estilo.font.color.rgb = RGBColor(0, 0, 0)
            estilo.paragraph_format.alignment = alineacion
            estilo.paragraph_format.line_spacing = 1.5
            estilo.paragraph_format.space_before = Pt(6)
            estilo.paragraph_format.space_after = Pt(0)
            estilo.paragraph_format.keep_with_next = True
        for nombre in ("Caption", "List Bullet"):
            estilo = estilos[nombre]
            _fijar_fuente(estilo.font, FUENTE)
            estilo.font.size = Pt(12)
            estilo.font.bold = False
            estilo.font.italic = False
            estilo.font.color.rgb = RGBColor(0, 0, 0)
        estilos["Caption"].paragraph_format.keep_with_next = True
        estilos["Caption"].paragraph_format.line_spacing = 1.0
        estilos["Caption"].paragraph_format.space_before = Pt(10)
        estilos["Caption"].paragraph_format.space_after = Pt(4)

    def _activar_actualizacion_de_campos(self):
        """pide a word actualizar los campos, y por tanto los índices, al abrir el archivo"""
        ajustes = self.doc.settings.element
        elemento = OxmlElement("w:updateFields")
        elemento.set(qn("w:val"), "true")
        ajustes.append(elemento)

    # texto en línea

    def agregar_inline(self, parrafo, texto, negrita=False, cursiva=False, tamano=None):
        """escribe texto con **negrita**, *cursiva* y `código` en línea"""
        for trozo in RE_INLINE.split(texto):
            if not trozo:
                continue
            es_codigo = trozo.startswith("`") and trozo.endswith("`") and len(trozo) > 2
            es_negrita = trozo.startswith("**") and trozo.endswith("**") and len(trozo) > 4
            es_cursiva = trozo.startswith("*") and trozo.endswith("*") and not es_negrita and len(trozo) > 2
            limpio = trozo[1:-1] if es_codigo else trozo[2:-2] if es_negrita else trozo[1:-1] if es_cursiva else trozo
            run = parrafo.add_run(limpio)
            run.bold = negrita or es_negrita
            run.italic = cursiva or es_cursiva
            if es_codigo:
                _fijar_fuente(run.font, FUENTE_CODIGO)
                run.font.size = Pt(10)
            elif tamano:
                run.font.size = Pt(tamano)

    # carátula, encabezado y pie

    def _centrado(self, texto, tamano=12, negrita=False, color=None, antes=0, despues=0, interlineado=1.0, fuente=FUENTE):
        """párrafo centrado de una línea con opciones de formato"""
        p = self.doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.space_before = Pt(antes)
        p.paragraph_format.space_after = Pt(despues)
        p.paragraph_format.line_spacing = interlineado
        run = p.add_run(texto)
        _fijar_fuente(run.font, fuente)
        run.font.size = Pt(tamano)
        run.bold = negrita
        if color is not None:
            run.font.color.rgb = color
        return p

    def _imagen_centrada(self, ruta, alto_cm, antes=0, despues=0):
        """párrafo centrado con una imagen de alto fijo y proporción original"""
        p = self.doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.space_before = Pt(antes)
        p.paragraph_format.space_after = Pt(despues)
        p.paragraph_format.line_spacing = 1.0
        if Path(ruta).exists():
            p.add_run().add_picture(str(ruta), height=Cm(alto_cm))
        return p

    def agregar_portada(self, meta):
        """réplica de Resources/Formato_Portadada.png con los datos de meta.json"""
        self._centrado(meta["universidad"].upper(), 14, True, RGBColor(0, 0, 0), antes=6)
        self._centrado(meta["facultad"].upper(), 12, True, GRIS_PORTADA, antes=2)
        if meta.get("carrera"):
            self._centrado(meta["carrera"], 12, False, GRIS_PORTADA, antes=2)
        self._centrado("GRUPO %s" % meta["grupo"], 12, True, AZUL_PORTADA, antes=18, despues=10)
        self._imagen_centrada(self.logo_ficct, 6.0, despues=14)
        self._centrado(meta["titulo"].upper(), 13, True, AZUL_PORTADA, despues=14)
        self._centrado("Integrantes:", 12, True, despues=4)
        self._tabla_integrantes(meta["integrantes"])
        self._centrado(meta["asignatura_nombre"], 12, True, antes=26)
        self._centrado(meta["asignatura_codigo"], 12)
        if meta.get("docente"):
            self._centrado("Docente: %s" % meta["docente"], 12, antes=8)
        self._imagen_centrada(self.logo_uagrm, 2.2, antes=14)
        self._centrado(meta["lugar"], 11, antes=10)
        self._centrado(meta["fecha"], 11)

    def _tabla_integrantes(self, integrantes):
        """tabla sin bordes con nombre y registro, centrada como en el modelo"""
        tabla = self.doc.add_table(rows=len(integrantes), cols=2)
        tabla.alignment = WD_TABLE_ALIGNMENT.CENTER
        tabla.autofit = False
        for columna, ancho in zip(tabla.columns, (8.5, 3.5)):
            columna.width = Cm(ancho)
        _bordes_tabla(tabla, apa=False)
        for fila, persona in zip(tabla.rows, integrantes):
            for celda, texto, ancho in zip(fila.cells, (persona["nombre"], persona["registro"]), (8.5, 3.5)):
                celda.width = Cm(ancho)
                p = celda.paragraphs[0]
                p.paragraph_format.line_spacing = 1.0
                run = p.add_run(texto)
                _fijar_fuente(run.font, FUENTE)
                run.font.size = Pt(12)

    def configurar_encabezado_y_pie(self):
        """encabezado con logos y pie con página X de Y desde la segunda página"""
        seccion = self.doc.sections[0]
        seccion.different_first_page_header_footer = True
        encabezado = seccion.header
        p = encabezado.paragraphs[0]
        p.paragraph_format.line_spacing = 1.0
        p.paragraph_format.tab_stops.add_tab_stop(Cm(ANCHO_TEXTO_CM / 2), WD_TAB_ALIGNMENT.CENTER)
        p.paragraph_format.tab_stops.add_tab_stop(Cm(ANCHO_TEXTO_CM), WD_TAB_ALIGNMENT.RIGHT)
        if self.logo_ficct.exists():
            p.add_run().add_picture(str(self.logo_ficct), height=Cm(1.2))
        centro = p.add_run("\tUAGRM · FICCT · ELC107\t")
        _fijar_fuente(centro.font, FUENTE)
        centro.font.size = Pt(10)
        if self.logo_uagrm.exists():
            p.add_run().add_picture(str(self.logo_uagrm), height=Cm(1.2))
        _borde_inferior(p)
        p.paragraph_format.space_after = Pt(8)
        pie = seccion.footer.paragraphs[0]
        pie.alignment = WD_ALIGN_PARAGRAPH.CENTER
        pie.paragraph_format.line_spacing = 1.0
        pie.add_run("Página ")
        _agregar_campo(pie, "PAGE", "2")
        pie.add_run(" de ")
        _agregar_campo(pie, "NUMPAGES", "20")
        for run in pie.runs:
            _fijar_fuente(run.font, FUENTE)
            run.font.size = Pt(10)

    # índices

    def _titulo_de_indice(self, texto):
        """título centrado en negrita que no entra en el índice porque no es un Heading
        siempre empieza página nueva"""
        p = self.doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.page_break_before = True
        run = p.add_run(texto)
        run.bold = True

    def _campo_de_indice(self, instruccion):
        """párrafo con un campo de índice y un texto provisional"""
        p = self.doc.add_paragraph()
        p.paragraph_format.line_spacing = 1.15
        _agregar_campo(p, instruccion, "Clic derecho y Actualizar campo para generar el índice", sucio=True)

    def portada_manual(self, meta, titulo):
        """portada sencilla del manual, logos, título y datos del grupo"""
        self._imagen_centrada(self.logo_ficct, 4.0, antes=30, despues=12)
        self._centrado(meta["universidad"].upper(), 13, True, antes=6)
        self._centrado(meta["facultad"].upper(), 11, True, GRIS_PORTADA, antes=2, despues=24)
        self._centrado(titulo.upper(), 18, True, AZUL_PORTADA, antes=30, despues=12)
        self._centrado(meta["titulo"], 12, False, despues=24)
        self._centrado("%s, grupo %s" % (meta["asignatura"], meta["grupo"]), 12)
        self._centrado(meta["lugar"], 11, antes=8)
        self._centrado(meta["fecha"], 11)

    def agregar_indices(self, completo=True):
        """tabla de contenido y, si completo, índice de figuras e índice de tablas"""
        self._titulo_de_indice("Tabla de contenido")
        self._campo_de_indice('TOC \\o "1-3" \\h \\z \\u')
        if not completo:
            return
        self._titulo_de_indice("Índice de figuras")
        self._campo_de_indice('TOC \\h \\z \\c "Figura"')
        titulo_tablas = self.doc.add_paragraph()
        titulo_tablas.alignment = WD_ALIGN_PARAGRAPH.CENTER
        titulo_tablas.paragraph_format.space_before = Pt(18)
        titulo_tablas.add_run("Índice de tablas").bold = True
        self._campo_de_indice('TOC \\h \\z \\c "Tabla"')

    # bloques

    def escribir_bloques(self, bloques, referencias=False):
        """escribe una lista de bloques, adjunta notas a figuras y tablas y detecta la sección de referencias"""
        i = 0
        while i < len(bloques):
            bloque = bloques[i]
            siguiente = bloques[i + 1] if i + 1 < len(bloques) else None
            nota = None
            if bloque[0] in ("table", "image", "placeholder") and siguiente and siguiente[0] == "para" and siguiente[1].startswith("Nota:"):
                nota = siguiente[1][len("Nota:"):].strip()
                i += 1
            self._escribir_bloque(bloque, nota, referencias)
            i += 1

    def _escribir_bloque(self, bloque, nota, referencias):
        """despacha cada tipo de bloque a su método"""
        tipo = bloque[0]
        if tipo == "heading":
            titulo = self.doc.add_heading(bloque[2], level=bloque[1])
            # cada sección principal empieza en página nueva
            titulo.paragraph_format.page_break_before = bloque[1] == 1 and self.salto_en_h1
        elif tipo == "para":
            self._parrafo(bloque[1], referencias)
        elif tipo == "bullets":
            self._lista(bloque[1], numerada=False)
        elif tipo == "numbered":
            self._lista(bloque[1], numerada=True)
        elif tipo == "table":
            self._tabla(bloque[1], bloque[2], nota)
        elif tipo == "code":
            self._codigo(bloque[2])
        elif tipo == "image":
            self._imagen(bloque[1], bloque[2], nota)
        elif tipo == "equation":
            self._ecuacion(bloque[1])
        elif tipo == "placeholder":
            self._captura(bloque[1], nota)
        else:
            raise ValueError("bloque desconocido: %s" % tipo)

    def _parrafo(self, texto, referencias=False):
        """párrafo de cuerpo con sangría de primera línea, o sangría francesa en referencias"""
        if texto.startswith("Nota:"):
            self._nota(texto[len("Nota:"):].strip())
            return
        p = self.doc.add_paragraph()
        if referencias:
            p.paragraph_format.left_indent = Cm(1.27)
            p.paragraph_format.first_line_indent = Cm(-1.27)
        else:
            p.paragraph_format.first_line_indent = Cm(1.27)
        p.alignment = WD_ALIGN_PARAGRAPH.LEFT
        self.agregar_inline(p, texto)

    def _nota(self, texto):
        """nota apa bajo figuras y tablas, la palabra Nota en cursiva"""
        p = self.doc.add_paragraph()
        p.paragraph_format.line_spacing = 1.0
        p.paragraph_format.space_after = Pt(10)
        run = p.add_run("Nota. ")
        run.italic = True
        run.font.size = Pt(10)
        self.agregar_inline(p, texto, tamano=10)

    def _lista(self, items, numerada):
        """lista con viñetas reales, o numerada con números escritos a mano para no arrastrar la cuenta"""
        for numero, item in enumerate(items, 1):
            if numerada:
                p = self.doc.add_paragraph()
                p.paragraph_format.left_indent = Cm(1.9)
                p.paragraph_format.first_line_indent = Cm(-0.63)
                p.add_run("%d. " % numero)
            else:
                p = self.doc.add_paragraph(style="List Bullet")
            self.agregar_inline(p, item)

    def _titulo_con_secuencia(self, etiqueta, titulo):
        """título apa con campo SEQ, Figura N o Tabla N en negrita y el texto en cursiva"""
        if etiqueta == "Figura":
            self.figuras += 1
            numero = self.figuras
        else:
            self.tablas += 1
            numero = self.tablas
        p = self.doc.add_paragraph(style="Caption")
        r = p.add_run(etiqueta + " ")
        r.bold = True
        _agregar_campo(p, "SEQ %s \\* ARABIC" % etiqueta, str(numero), negrita=True)
        punto = p.add_run(". ")
        punto.bold = True
        titulo_run = p.add_run(titulo)
        titulo_run.italic = True
        return numero

    def _tabla(self, titulo, filas, nota):
        """tabla con título arriba, encabezado en negrita, estilo apa y nota abajo"""
        if titulo:
            self._titulo_con_secuencia("Tabla", titulo)
        columnas = max(len(f) for f in filas)
        tabla = self.doc.add_table(rows=len(filas), cols=columnas)
        tabla.alignment = WD_TABLE_ALIGNMENT.CENTER
        _bordes_tabla(tabla)
        for indice, fila in enumerate(filas):
            for j in range(columnas):
                p = tabla.rows[indice].cells[j].paragraphs[0]
                p.paragraph_format.line_spacing = 1.0
                self.agregar_inline(p, fila[j] if j < len(fila) else "", negrita=indice == 0, tamano=10)
        _linea_bajo_fila(tabla.rows[0])
        # las tablas sin título, como las del manual, no llevan nota por defecto
        if nota or titulo:
            self._nota(nota or "Elaboración propia.")

    def _codigo(self, texto):
        """bloque de código en courier new 9 con fondo gris claro, una línea por párrafo"""
        for linea in texto.split("\n"):
            p = self.doc.add_paragraph()
            p.paragraph_format.line_spacing = 1.0
            p.paragraph_format.left_indent = Cm(0.3)
            p.paragraph_format.right_indent = Cm(0.3)
            _sombrear(p, "F2F2F2")
            run = p.add_run(linea.replace("\t", "    ") if linea else " ")
            _fijar_fuente(run.font, FUENTE_CODIGO)
            run.font.size = Pt(9)
        self.doc.add_paragraph().paragraph_format.line_spacing = 0.6

    def _ruta_imagen(self, ruta):
        """resuelve una ruta relativa a la raíz del repositorio"""
        candidata = Path(ruta)
        if not candidata.is_absolute():
            candidata = self.raiz / ruta
        if not candidata.exists():
            raise FileNotFoundError("no existe la imagen %s, ejecute los scripts que la generan" % ruta)
        return candidata

    def _imagen(self, titulo, ruta, nota):
        """figura con título arriba, imagen centrada que cabe en la página y nota abajo"""
        archivo = self._ruta_imagen(ruta)
        self._titulo_con_secuencia("Figura", titulo)
        ancho_px, alto_px = Image.open(archivo).size
        ancho_cm = min(ANCHO_TEXTO_CM - 0.5, 15.0)
        if ancho_cm * alto_px / ancho_px > 17.0:
            ancho_cm = 17.0 * ancho_px / alto_px
        p = self.doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.line_spacing = 1.0
        p.paragraph_format.keep_with_next = True
        p.add_run().add_picture(str(archivo), width=Cm(ancho_cm))
        self._nota(nota or "Elaboración propia.")

    def _captura(self, descripcion, nota):
        """recuadro gris que los estudiantes reemplazan por una captura real"""
        self._titulo_con_secuencia("Figura", descripcion[:1].upper() + descripcion[1:])
        tabla = self.doc.add_table(rows=1, cols=1)
        tabla.alignment = WD_TABLE_ALIGNMENT.CENTER
        _bordes_tabla(tabla, apa=False)
        celda = tabla.rows[0].cells[0]
        propiedades = celda._tc.get_or_add_tcPr()
        sombra = OxmlElement("w:shd")
        sombra.set(qn("w:val"), "clear")
        sombra.set(qn("w:fill"), "D9D9D9")
        propiedades.append(sombra)
        p = celda.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.space_before = Pt(40)
        p.paragraph_format.space_after = Pt(40)
        run = p.add_run("Insertar captura: %s" % descripcion)
        run.italic = True
        self._nota(nota or "Captura de pantalla de la propia ejecución.")
        self.capturas.append(descripcion)

    def _ecuacion(self, latex):
        """renderiza la ecuación con mathtext y la inserta centrada con su número a la derecha"""
        self.ecuaciones += 1
        ruta = self.temporal / ("ecuacion_%d.png" % self.ecuaciones)
        figura = plt.figure(figsize=(0.1, 0.1))
        try:
            figura.text(0, 0, "$%s$" % latex, fontsize=15)
            figura.savefig(str(ruta), dpi=300, bbox_inches="tight", pad_inches=0.05, facecolor="white")
        except ValueError as error:
            raise ValueError("ecuación inválida para mathtext: %s, error: %s" % (latex, error))
        finally:
            plt.close(figura)
        p = self.doc.add_paragraph()
        p.paragraph_format.line_spacing = 1.0
        p.paragraph_format.space_before = Pt(6)
        p.paragraph_format.space_after = Pt(8)
        p.paragraph_format.tab_stops.add_tab_stop(Cm(ANCHO_TEXTO_CM / 2), WD_TAB_ALIGNMENT.CENTER)
        p.paragraph_format.tab_stops.add_tab_stop(Cm(ANCHO_TEXTO_CM), WD_TAB_ALIGNMENT.RIGHT)
        p.add_run("\t")
        ancho_px, _ = Image.open(ruta).size
        p.add_run().add_picture(str(ruta), width=Cm(min(ancho_px / 300 * 2.54, 13.0)))
        p.add_run("\t(%d)" % self.ecuaciones)

    def guardar(self, destino):
        """guarda el docx en disco"""
        Path(destino).parent.mkdir(parents=True, exist_ok=True)
        self.doc.save(str(destino))
