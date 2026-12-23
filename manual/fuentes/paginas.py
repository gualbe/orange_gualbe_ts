# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Gualberto Asencio Cortés
# Part of orange_gualbe_ts. See the LICENSE and NOTICE files for details.
"""Busca en el PDF la página de cada título, para el índice.

Uso: python paginas.py MANUAL.pdf indice.json paginas.json"""
import json
import re
import sys

import pypdfium2


def limpio(t):
    return re.sub(r"\s+", "", t)


pdf = pypdfium2.PdfDocument(sys.argv[1])
textos = [limpio(p.get_textpage().get_text_range()) for p in pdf]
with open(sys.argv[2]) as f:
    indice = json.load(f)
# el índice ocupa las páginas que siguen a la portada: el primer título va detrás
inicio = next(i for i, t in enumerate(textos)
              if limpio(indice[0][1]) in t and "Contenido" not in t
              and limpio(indice[3][1]) not in t)
paginas, i = {}, inicio
for nivel, texto, marca in indice:
    i = next(j for j in range(i, len(textos)) if limpio(texto) in textos[j])
    paginas[marca] = i + 1
with open(sys.argv[3], "w") as f:
    json.dump(paginas, f)
print(len(textos), "páginas;", len(paginas), "títulos localizados")
