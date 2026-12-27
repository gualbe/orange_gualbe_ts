#!/bin/zsh
# SPDX-License-Identifier: GPL-3.0-or-later
# Rehace el manual (PDF y web) a partir de las imágenes y cifras de una carpeta. Hace también el
# Word del que sale el PDF y con el que se compara la web: se queda en este equipo, no se sube.
#   1. $ORANGE manual/fuentes/ejercicios.py IMAGENES   (monta y ejecuta los flujos)
#   2. $ORANGE manual/fuentes/graficos.py IMAGENES     (gráficos y esquemas)
#   3. QT_QPA_PLATFORM=cocoa $ORANGE assets/generar_ejemplos.py --imagenes IMAGENES
#      (lienzos de los ejemplos, solo para la web)
#   4. PYDOCX=… manual/fuentes/crear.sh IMAGENES [web]
#   5. $ORANGE manual/fuentes/comprobar.py IMAGENES    (los .ows de docs/descargas)
# Con «web» solo rehace docs/, si el Word no cambia (p. ej. al tocar la ayuda de doc/).
# ORANGE es el Python de Orange; PYDOCX, uno con python-docx, pypdfium2, pillow y docutils.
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
if [[ $2 != web ]]; then
# dos pasadas: la primera averigua en qué página cae cada título
for pasada in 1 2; do
  "$PYDOCX" -B generar_manual.py "$IMAGENES" "$TMP/$NOMBRE.docx" "$TMP/paginas.json"
  "$SOFFICE" "-env:UserInstallation=file://$TMP/lo" --headless --convert-to pdf \
    --outdir "$TMP" "$TMP/$NOMBRE.docx" >/dev/null 2>&1
  "$PYDOCX" -B paginas.py "$TMP/$NOMBRE.pdf" "$IMAGENES/indice.json" "$TMP/paginas.json"
done
cp "$TMP/$NOMBRE.docx" "$TMP/$NOMBRE.pdf" "$DESTINO/"
fi
# al final: la web ofrece el PDF recién hecho
"$PYDOCX" -B manual_web.py "$IMAGENES"
"$PYDOCX" -B web/comprobar.py
ls -lh "$DESTINO"/$NOMBRE.*
