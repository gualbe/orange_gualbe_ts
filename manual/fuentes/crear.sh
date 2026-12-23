#!/bin/zsh
# SPDX-License-Identifier: GPL-3.0-or-later
# Rehace el manual (Word y PDF) a partir de las imágenes y cifras de una carpeta.
#   1. $ORANGE manual/fuentes/ejercicios.py IMAGENES   (monta y ejecuta los flujos)
#   2. $ORANGE manual/fuentes/graficos.py IMAGENES     (gráficos y esquemas)
#   3. PYDOCX=… manual/fuentes/crear.sh IMAGENES
# ORANGE es el Python de Orange; PYDOCX, uno con python-docx y pypdfium2.
set -e
IMAGENES=$1
PYDOCX=${PYDOCX:-python3}
SOFFICE=${SOFFICE:-/Applications/LibreOffice.app/Contents/MacOS/soffice}
FUENTES=${0:A:h}
DESTINO=${FUENTES:h}
NOMBRE=Manual_usuario_orange_gualbe_ts
TMP=$(mktemp -d)
trap 'rm -rf "$TMP"' EXIT
cd "$FUENTES"
# dos pasadas: la primera averigua en qué página cae cada título
for pasada in 1 2; do
  "$PYDOCX" -B generar_manual.py "$IMAGENES" "$TMP/$NOMBRE.docx" "$TMP/paginas.json"
  "$SOFFICE" "-env:UserInstallation=file://$TMP/lo" --headless --convert-to pdf \
    --outdir "$TMP" "$TMP/$NOMBRE.docx" >/dev/null 2>&1
  "$PYDOCX" -B paginas.py "$TMP/$NOMBRE.pdf" "$IMAGENES/indice.json" "$TMP/paginas.json"
done
cp "$TMP/$NOMBRE.docx" "$TMP/$NOMBRE.pdf" "$DESTINO/"
ls -lh "$DESTINO"/$NOMBRE.*
