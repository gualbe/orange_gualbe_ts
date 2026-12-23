# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Gualberto Asencio Cortés
# Part of orange_gualbe_ts. See the LICENSE and NOTICE files for details.
"""Manual de usuario en Word: la portada, el índice y el texto de contenido.py. Lo llama
crear.sh.

Uso: python generar_manual.py CARPETA_DE_IMAGENES SALIDA.docx [paginas.json]"""
import json
import os
import sys

from docx.shared import Cm, Pt

import maqueta
from contenido import FECHA, TITULO, VERSION, contenido
from maqueta import CENTRO, GRIS, aire, doc, escribe_indice, h1, parrafo, prepara

IMG, SALIDA = sys.argv[1:3]
PAGINAS = {}
if len(sys.argv) > 3 and os.path.exists(sys.argv[3]):
    with open(sys.argv[3]) as f:
        PAGINAS = json.load(f)


def img(nombre):
    return os.path.join(IMG, nombre + ".png")


prepara(TITULO, "Gualberto Asencio Cortés",
        "Add-on de series temporales para Orange Data Mining")

# --- portada -----------------------------------------------------------------
aire(60)
p = doc.add_paragraph()
p.alignment = CENTRO
for icono in ("owlagvariables", "owtimefeatures", "owdependencygraph",
              "owregressionmodel"):
    d = p.add_run().add_picture(img("icono_" + icono), width=Cm(2.6))
    d._inline.docPr.set("descr", "Icono de un widget del add-on")
    p.add_run("  ")
p = doc.add_paragraph(style="Title")
p.alignment = CENTRO
p.paragraph_format.space_before = Pt(26)
p.add_run("Series temporales en Orange, paso a paso")
parrafo("Manual de usuario del add-on **orange_gualbe_ts**", centro=True, cuerpo=15,
        despues=4)
parrafo("Con nueve ejercicios resueltos y sus datos", centro=True, cuerpo=12,
        color=GRIS, despues=30)
p = doc.add_paragraph()
p.alignment = CENTRO
d = p.add_run().add_picture(img("flujo"), width=Cm(15.5))
d._inline.docPr.set("descr", "Flujo de Orange con los cuatro widgets del add-on")
parrafo(f"Versión {VERSION} del add-on · {FECHA}", centro=True, color=GRIS, antes=26,
        despues=2)
parrafo("**Gualberto Asencio Cortés**", centro=True, despues=0)

h1("Contenido", en_indice=False)
ancla = doc.add_paragraph()

contenido(maqueta, IMG)
escribe_indice(ancla, PAGINAS)
doc.save(SALIDA)
with open(os.path.join(IMG, "indice.json"), "w") as f:
    json.dump(maqueta.indice, f, ensure_ascii=False)
