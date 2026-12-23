# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Gualberto Asencio Cortés
# Part of orange_gualbe_ts. See the LICENSE and NOTICE files for details.
"""Piezas con las que generar_manual.py compone el Word (python-docx)."""
import datetime
import os
import re

from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_TAB_ALIGNMENT, WD_TAB_LEADER
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

VERDE_HEX, CLARO = "1F6F6F", "E9F5F4"
VERDE = RGBColor.from_string(VERDE_HEX)
GRIS = RGBColor(0x55, 0x5B, 0x61)
LETRA, CODIGO = "Arial", "Courier New"
ANCHO = 16.6        # cm de texto
CENTRO = WD_ALIGN_PARAGRAPH.CENTER

doc = Document()
indice = []         # (nivel, texto, marcador)
_figuras = [0]


def _el(nombre, **atributos):
    e = OxmlElement("w:" + nombre)
    for k, v in atributos.items():
        e.set(qn("w:" + k), str(v))
    return e


def _estilo(nombre, cuerpo, negrita=False, color=None, antes=0, despues=5,
            seguido=False):
    s = doc.styles[nombre]
    s.font.name, s.font.size, s.font.bold = LETRA, Pt(cuerpo), negrita
    s.font.italic = False
    if color is not None:
        s.font.color.rgb = color
    fuentes = s.element.get_or_add_rPr().find(qn("w:rFonts"))
    for a in ("ascii", "hAnsi", "cs", "eastAsia"):
        fuentes.set(qn("w:" + a), LETRA)
    for a in ("asciiTheme", "hAnsiTheme", "cstheme", "eastAsiaTheme"):
        fuentes.attrib.pop(qn("w:" + a), None)
    f = s.paragraph_format
    f.space_before, f.space_after = Pt(antes), Pt(despues)
    f.keep_with_next = seguido
    return s


def prepara(titulo, autor, asunto):
    s = doc.sections[0]
    s.page_width, s.page_height = Cm(21), Cm(29.7)
    s.left_margin = s.right_margin = Cm(2.2)
    s.top_margin, s.bottom_margin = Cm(2.3), Cm(2.0)
    normal = _estilo("Normal", 10.5)
    normal.paragraph_format.line_spacing = 1.15
    normal.element.get_or_add_rPr().append(_el("lang", val="es-ES", eastAsia="es-ES"))
    _estilo("Title", 30, True, VERDE, 0, 6)
    _estilo("Heading 1", 20, True, VERDE, 0, 10, True)
    _estilo("Heading 2", 14, True, VERDE, 14, 6, True)
    _estilo("Heading 3", 11.5, True, RGBColor(0x22, 0x26, 0x2A), 10, 4, True)
    _estilo("List Bullet", 10.5, despues=3)
    borde = doc.styles["Title"].element.pPr.find(qn("w:pBdr"))
    if borde is not None:
        doc.styles["Title"].element.pPr.remove(borde)

    s.different_first_page_header_footer = True
    p = s.header.paragraphs[0]
    p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    _run(p, titulo, 8.5, GRIS)
    _filete(p, "BFC5CA", 4)
    p = s.footer.paragraphs[0]
    p.alignment = CENTRO
    _campo(p, "PAGE", "1", 9, GRIS)
    zoom = doc.settings.element.find(qn("w:zoom"))
    if zoom is not None:        # la plantilla de python-docx no lo trae
        zoom.set(qn("w:percent"), "100")
    c = doc.core_properties
    c.title, c.author, c.language, c.subject = titulo, autor, "es-ES", asunto
    c.comments = ""
    c.created = c.modified = datetime.datetime.now(datetime.timezone.utc)


def _run(p, texto, cuerpo=None, color=None, negrita=None):
    r = p.add_run(texto)
    if cuerpo:
        r.font.size = Pt(cuerpo)
    if color is not None:
        r.font.color.rgb = color
    r.bold = negrita
    return r


def _campo(p, instruccion, valor, cuerpo=None, color=None, negrita=None):
    for tipo in ("begin", None, "separate", "valor", "end"):
        r = _run(p, "", cuerpo, color, negrita)
        if tipo is None:
            e = _el("instrText")
            e.set(qn("xml:space"), "preserve")
            e.text = f" {instruccion} "
        elif tipo == "valor":
            e = _el("t")
            e.text = valor
        else:
            e = _el("fldChar", fldCharType=tipo)
        r._r.append(e)


def _filete(p, color, grosor):
    borde = _el("pBdr")
    borde.append(_el("bottom", val="single", sz=grosor, space=4, color=color))
    ppr = p._p.get_or_add_pPr()
    # el esquema exige pBdr antes de shd, tabs, spacing, ind y jc
    for hijo in ppr:
        if hijo.tag.split("}")[1] in ("shd", "tabs", "spacing", "ind", "jc", "rPr"):
            hijo.addprevious(borde)
            return
    ppr.append(borde)


FICHA = re.compile(r"(\*\*[^*]+\*\*|`[^`]+`|«[^»]+»|_[^_`]+_(?=\W|$))")


def rico(p, texto, cuerpo=None, color=None):
    """**negrita**, _cursiva_, `código` y «etiqueta de la interfaz»."""
    for parte in FICHA.split(texto):
        if not parte:
            continue
        if parte.startswith("**"):
            _run(p, parte[2:-2], cuerpo, color, True)
        elif parte.startswith("`"):
            r = _run(p, parte[1:-1].replace(" ", "\u00a0") if len(parte) < 30
                     else parte[1:-1], (cuerpo or 10.5) - 0.5, RGBColor(0x7A, 0x2E, 0x0E))
            r.font.name = CODIGO
            r._r.rPr.rFonts.set(qn("w:cs"), CODIGO)
        elif parte.startswith("«"):
            _run(p, parte, cuerpo, VERDE, True)
        elif parte.startswith("_"):
            _run(p, parte[1:-1], cuerpo, color).italic = True
        else:
            _run(p, parte, cuerpo, color)
    return p


def parrafo(texto, centro=False, cuerpo=None, color=None, antes=None, despues=None,
            seguido=False, donde=None):
    p = (donde or doc).add_paragraph()
    rico(p, texto, cuerpo, color)
    f = p.paragraph_format
    if centro:
        p.alignment = CENTRO
    if antes is not None:
        f.space_before = Pt(antes)
    if despues is not None:
        f.space_after = Pt(despues)
    if seguido:
        f.keep_with_next = True
    return p


def lista(*textos, donde=None, cuerpo=None):
    for t in textos:
        p = (donde or doc).add_paragraph(style="List Bullet")
        rico(p, t, cuerpo)


def _titulo(nivel, texto, en_indice=True, pagina=False):
    p = doc.add_paragraph(style=f"Heading {nivel}")
    if pagina:
        p.paragraph_format.page_break_before = True
    p.add_run(texto)
    if en_indice and nivel < 3:
        marca = f"_t{len(indice)}"
        inicio = _el("bookmarkStart", id=len(indice), name=marca)
        p._p.insert(1 if p._p.pPr is not None else 0, inicio)
        p._p.append(_el("bookmarkEnd", id=len(indice)))
        indice.append((nivel, texto, marca))
    return p


def h1(texto, en_indice=True):
    _filete(_titulo(1, texto, en_indice, True), VERDE_HEX, 12)


def h2(texto, pagina=False):
    _titulo(2, texto, pagina=pagina)


def h3(texto):
    _titulo(3, texto)


def _celda(c, fondo=None, borde="FFFFFF", izquierda=None):
    tcpr = c._tc.get_or_add_tcPr()
    bordes = _el("tcBorders")
    for lado in ("top", "left", "bottom", "right"):
        grueso = lado == "left" and izquierda
        bordes.append(_el(lado, val="single", sz=36 if grueso else 4, space=0,
                          color=izquierda if grueso else borde))
    tcpr.append(bordes)
    if fondo:
        tcpr.append(_el("shd", val="clear", color="auto", fill=fondo))


def _tabla(filas, anchos, margenes=(50, 90)):
    t = doc.add_table(rows=filas, cols=len(anchos))
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    t.autofit = False
    m = _el("tblCellMar")
    for lado, v in (("top", margenes[0]), ("left", margenes[1]),
                    ("bottom", margenes[0]), ("right", margenes[1])):
        m.append(_el(lado, w=v, type="dxa"))
    aspecto = t._tbl.tblPr.find(qn("w:tblLook"))
    aspecto.addprevious(m) if aspecto is not None else t._tbl.tblPr.append(m)
    for g, w in zip(t._tbl.tblGrid.findall(qn("w:gridCol")), anchos):
        g.set(qn("w:w"), str(int(w * 567)))
    for fila in t.rows:
        fila._tr.get_or_add_trPr().append(_el("cantSplit"))
        for c, w in zip(fila.cells, anchos):
            c.width = Cm(w)
            c.paragraphs[0].paragraph_format.space_after = Pt(0)
    return t


def aire(puntos=4):
    p = doc.add_paragraph()
    f = p.paragraph_format
    f.space_after, f.line_spacing = Pt(0), Pt(puntos + 2)
    return p


def _junta(t):
    """Que la tabla no se parta entre páginas: cada fila, con la siguiente."""
    for fila in t.rows[:-1]:
        for c in fila.cells:
            for p in c.paragraphs:
                p.paragraph_format.keep_with_next = True


def tabla(cabecera, filas, anchos, cuerpo=9.5, centradas=(), entera=None):
    t = _tabla(len(filas) + 1, anchos)
    t.rows[0]._tr.get_or_add_trPr().append(_el("tblHeader"))
    for c, texto in zip(t.rows[0].cells, cabecera):
        _celda(c, VERDE_HEX, "C9D1D6")
        _run(c.paragraphs[0], texto, cuerpo, RGBColor(255, 255, 255), True)
    for k, valores in enumerate(filas):
        for i, (c, v) in enumerate(zip(t.rows[k + 1].cells, valores)):
            _celda(c, "F4F9F9" if k % 2 else None, "C9D1D6")
            rico(c.paragraphs[0], v, cuerpo)
    for fila in t.rows:
        for i in centradas:
            fila.cells[i].paragraphs[0].alignment = CENTRO
    if entera if entera is not None else len(filas) <= 14:
        _junta(t)
    aire(8)


AVISOS = {"nota": ("Nota", "EAF3FB", "2C7FB8"),
          "consejo": ("Consejo", CLARO, "2F8F8C"),
          "atencion": ("Atención", "FFF3E2", "D07A00"),
          "objetivo": ("Qué vas a aprender", CLARO, VERDE_HEX),
          "comprueba": ("Comprueba tu resultado", "F1EFFA", "6A51A3"),
          "mas": ("Da un paso más", "F4F5F6", "6B737B")}


def aviso(tipo, *textos, titulo=None):
    nombre, fondo, color = AVISOS[tipo]
    t = _tabla(1, [ANCHO], (110, 190))
    c = t.rows[0].cells[0]
    _celda(c, fondo, fondo, color)
    p = c.paragraphs[0]
    _run(p, titulo or nombre, 10.5, RGBColor.from_string(color), True)
    p.paragraph_format.space_after = Pt(3)
    for x in textos:
        if isinstance(x, (list, tuple)):
            lista(*x, donde=c, cuerpo=10)
        else:
            parrafo(x, donde=c, cuerpo=10, despues=3)
    aire(8)


def figura(ruta, ancho, pie, alt=None):
    p = doc.add_paragraph()
    p.alignment = CENTRO
    p.paragraph_format.keep_with_next = True
    p.paragraph_format.space_after = Pt(3)
    p.paragraph_format.space_before = Pt(4)
    dibujo = p.add_run().add_picture(ruta, width=Cm(ancho))
    texto = re.sub(r"[*`_«»]", "", alt or pie)
    dibujo._inline.docPr.set("descr", texto)
    dibujo._inline.docPr.set("name", os.path.basename(ruta))
    _figuras[0] += 1
    q = doc.add_paragraph()
    q.alignment = CENTRO
    q.paragraph_format.space_after = Pt(10)
    _run(q, f"Figura {_figuras[0]}. ", 9, GRIS, True)
    rico(q, pie, 9, GRIS)


def _numero(c, n):
    _celda(c, VERDE_HEX)
    c.paragraphs[0].alignment = CENTRO
    _run(c.paragraphs[0], str(n), 11, RGBColor(255, 255, 255), True)


def leyenda(*textos):
    """Lo que señala cada número de la captura anterior."""
    t = _tabla(len(textos), [0.8, ANCHO - 0.8], (35, 90))
    for n, (fila, x) in enumerate(zip(t.rows, textos), 1):
        _numero(fila.cells[0], n)
        _celda(fila.cells[1])
        rico(fila.cells[1].paragraphs[0], x, 10)
    _junta(t)
    aire(8)


def pasos(*textos, desde=1):
    t = _tabla(len(textos), [0.8, ANCHO - 0.8], (55, 90))
    for n, (fila, x) in enumerate(zip(t.rows, textos), desde):
        _numero(fila.cells[0], n)
        _celda(fila.cells[1])
        partes = x if isinstance(x, (list, tuple)) else [x]
        rico(fila.cells[1].paragraphs[0], partes[0])
        for y in partes[1:]:
            lista(y, donde=fila.cells[1], cuerpo=10)
    aire(8)


def codigo(*lineas):
    t = _tabla(1, [ANCHO], (90, 160))
    c = t.rows[0].cells[0]
    _celda(c, "F4F5F6", "DDE2E6")
    for i, x in enumerate(lineas):
        p = c.paragraphs[0] if i == 0 else c.add_paragraph()
        p.paragraph_format.space_after = Pt(0)
        _run(p, x, 9.5).font.name = CODIGO
    aire(8)


def fichas(elementos, ancho_icono=1.7):
    """Icono, nombre y descripción de cada widget."""
    t = _tabla(len(elementos), [2.4, ANCHO - 2.4], (70, 90))
    for fila, (icono, nombre, texto) in zip(t.rows, elementos):
        a, b = fila.cells
        _celda(a)
        _celda(b)
        a.paragraphs[0].alignment = CENTRO
        dibujo = a.paragraphs[0].add_run().add_picture(icono, width=Cm(ancho_icono))
        dibujo._inline.docPr.set("descr", "Icono de " + nombre)
        _run(b.paragraphs[0], nombre, 12, VERDE, True)
        parrafo(texto, donde=b, despues=0)
    aire(6)


def datos_ejercicio(*pares):
    anchos = [3.2, 3.0, 5.0, 5.4]
    t = _tabla(1, anchos, (60, 100))
    for c, (k, v) in zip(t.rows[0].cells, pares):
        _celda(c, CLARO)
        c.paragraphs[0].paragraph_format.keep_with_next = True
        _run(c.paragraphs[0], k + ": ", 9.5, VERDE, True)
        _run(c.paragraphs[0], v, 9.5)
    aire(6)


def escribe_indice(ancla, paginas):
    """Índice con enlaces; el número es un campo que Word puede actualizar."""
    for nivel, texto, marca in indice:
        p = doc.add_paragraph()
        f = p.paragraph_format
        f.tab_stops.add_tab_stop(Cm(ANCHO), WD_TAB_ALIGNMENT.RIGHT, WD_TAB_LEADER.DOTS)
        f.left_indent = Cm(0 if nivel == 1 else 0.7)
        f.space_before, f.space_after = Pt(7 if nivel == 1 else 0), Pt(2 if nivel == 1 else 1)
        f.line_spacing = 1.0
        cuerpo, color = (11, VERDE) if nivel == 1 else (10, None)
        _run(p, texto + "\t", cuerpo, color, nivel == 1)
        _campo(p, f"PAGEREF {marca} \\h", str(paginas.get(marca, "0")), cuerpo, color,
               nivel == 1)
        enlace = _el("hyperlink", anchor=marca, history=1)
        for r in list(p._p.findall(qn("w:r"))):
            enlace.append(r)
        p._p.append(enlace)
        ancla._p.addprevious(p._p)
    ancla._p.getparent().remove(ancla._p)
