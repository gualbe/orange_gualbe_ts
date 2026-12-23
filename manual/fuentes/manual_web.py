# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Gualberto Asencio Cortés
# Part of orange_gualbe_ts. See the LICENSE and NOTICE files for details.
"""Versión web del manual: lleva a docs/ el mismo texto que generar_manual.py pone en Word.

Uso: python manual_web.py CARPETA_DE_IMAGENES [carpeta de la web]     (por defecto, docs/)
Lo llama crear.sh. Los textos salen de contenido.py, de la ayuda (doc/widgets/*.rst) y de los
workflows de ejemplo; aquí solo está lo propio de la web: la portada, los resúmenes de las
tarjetas y las descargas."""
import os
import re
import sys
import tempfile
import zipfile
from xml.etree import ElementTree

import contenido
from contenido import FECHA, VERSION
from web import Sitio
from web.rst import ayuda
from web.sitio import Html, plano, rico

REPO = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
PAQUETE = os.path.join(REPO, "orangecontrib", "orange_gualbe_ts")
ASSETS, MANUAL = os.path.join(REPO, "assets"), os.path.join(REPO, "manual")
ICONOS = os.path.join(PAQUETE, "widgets", "icons")
EJERCICIOS, TUTORIALES = os.path.join(MANUAL, "ejercicios"), os.path.join(PAQUETE, "tutorials")
WORD = os.path.join(MANUAL, "Manual_usuario_orange_gualbe_ts.docx")
CM = 48     # px de pantalla por cada cm del Word
ESQUEMAS = ("flujo", "lag_lead", "prediccion", "ventanas")      # en la web, en vectorial

CONFIG = dict(
    nombre="orange_gualbe_ts", titulo="Utilidades de Series Temporales", version=VERSION,
    autor="Gualberto Asencio Cortés", anio=2026,
    licencia="Software libre con licencia [GPL-3.0 o posterior](https://github.com/gualbe/"
             "orange_gualbe_ts/blob/main/LICENSE). Orange Data Mining, Orange3-Timeseries y sus "
             "iconos son del Laboratorio de Bioinformática de la Universidad de Liubliana.",
    acento="#3EA6A6", acento_texto="#1F6F6F", icono=os.path.join(ICONOS, "category.svg"),
    portada=dict(
        titulo="Series temporales en Orange, paso a paso",
        lema="Prepara, entiende y pronostica datos que cambian en el tiempo, sin programar. "
             "Manual de usuario del add-on **orange_gualbe_ts**: cuatro widgets explicados "
             "opción a opción, nueve ejercicios resueltos y cinco ejemplos listos para abrir.",
        imagen=(os.path.join(ASSETS, "flujo.svg"),
                "Flujo de Orange con los cuatro widgets del add-on"),
        datos=[f"Versión {VERSION}", FECHA, "Gualberto Asencio Cortés"],
        empezar="capítulo 1"),
    descargas=[("Descargar PDF", WORD[:-4] + "pdf"), ("Descargar Word", WORD)],
    enlaces=[("Código en GitHub", "https://github.com/gualbe/orange_gualbe_ts"),
             ("Paquete en PyPI", "https://pypi.org/project/orange-gualbe-ts/")],
    url_publica="https://gualbe.github.io/orange_gualbe_ts/")

CAPITULOS = {
    "1": "Los cuatro widgets, cómo encajan y cuál te conviene.",
    "2": "Instala el add-on, descarga los ejercicios y abre los ejemplos.",
    "3": "Retardos, ventanas, horizonte y el error que hay que evitar: la fuga temporal.",
    "4": "Todas las opciones de cada widget y su ayuda completa.",
    "5": "De cargar una serie a comparar modelos, con sus datos y sus soluciones.",
    "6": "Expresiones comprobadas, listas para copiar.",
    "7": "Qué dice cada medida de error y cuándo fiarte de un modelo.",
    "8": "Qué significa cada mensaje y qué hacer.",
    "Apéndice A": "Entradas y salidas, reglas de oro y qué widget elegir.",
    "Apéndice B": "Los términos del manual, en una línea cada uno.",
    "Apéndice C": "Licencia, autores y cómo citar el add-on."}

# Widget: (resumen, ayuda, ejercicios que lo usan)
WIDGETS = {
    "Variables Lag/Lead": (
        "Pone en cada fila los valores anteriores o posteriores de una variable.",
        "lagvariables", "ejercicio 2 y ejercicio 3"),
    "Constructor de Variables Temporales": (
        "Crea variables con expresiones: medias móviles, cambios, recuentos, alertas…",
        "timefeatures", "ejercicio 4, ejercicio 5 y ejercicio 6"),
    "Grafo de Dependencias de Variables": (
        "Dibuja de qué depende cada variable que has creado y en qué instantes.",
        "dependencygraph", "ejercicio 5"),
    "Predicción vía Regresión": (
        "Pronostica una serie con el modelo de regresión que tú elijas.",
        "regressionmodel", "ejercicio 7, ejercicio 8 y [reto final](Reto_final._Los_turistas_del_próximo_año)")}
EJEMPLOS = "Los flujos de ejemplo del add-on"
RETO = {"Reto final. Los turistas del próximo año":
        "Elige tú los retardos para una serie mensual con huecos.",
        "Solución del reto": "El flujo resuelto, las cifras y su explicación."}

_MARCAS = re.compile(r"(\*\*[^*]+\*\*|`[^`]+`|«[^»]+»|_[^_`]+_(?=\W|$))")


def web(t):
    """Las marcas de maqueta.py, en HTML. Las «etiquetas» de Orange, en su color."""
    s = []
    for x in _MARCAS.split(t):
        if x.startswith("«"):
            s.append(f'<strong style="color:var(--accent-text)">{rico(x, False)}</strong>')
        elif x.startswith("_") and x.endswith("_") and len(x) > 2:
            s.append(rico(f"*{x[1:-1]}*"))
        elif x:
            s.append(rico(x))
    return Html("".join(s))


def carpeta_en_zip(carpeta, destino):
    """Toda la carpeta en un zip que sale idéntico si nada ha cambiado."""
    with zipfile.ZipFile(destino, "w", zipfile.ZIP_DEFLATED) as z:
        for f in sorted(x for x in os.listdir(carpeta) if not x.startswith(".")):
            i = zipfile.ZipInfo(f"{os.path.basename(carpeta)}/{f}", (2020, 1, 1, 0, 0, 0))
            i.compress_type, i.external_attr = zipfile.ZIP_DEFLATED, 0o644 << 16
            with open(os.path.join(carpeta, f), "rb") as g:
                z.writestr(i, g.read())
    return destino


class ManualWeb:
    """Las mismas piezas que maqueta.py, pero escriben en un Sitio. Lo que solo tiene
    sentido en papel (cuerpos, anchos de columna, saltos de página) se ignora."""
    GRIS = "gris"
    TONOS = dict(nota=("azul", "Nota"), consejo=("acento", "Consejo"),
                 atencion=("rojo", "Atención"), objetivo=("acento", "Qué vas a aprender"),
                 comprueba=("verde", "Comprueba tu resultado"),
                 mas=("violeta", "Da un paso más"))

    def __init__(self, salida, imagenes, tmp):
        self.s, self.imagenes, self.tmp = Sitio(salida, CONFIG), imagenes, tmp
        self._al_cerrar, self._sube = None, 0

    # ------------------------------------------------------- páginas
    def cierra(self):
        """Añade a la página que se acaba lo que solo tiene la web."""
        f, self._al_cerrar = self._al_cerrar, None
        if f:
            f()

    def h1(self, texto):
        self.cierra()
        self.s.capitulo(texto, CAPITULOS[texto.split(".")[0]])
        self._sube = None

    def h2(self, texto, pagina=False):
        propia = (texto in WIDGETS or texto in RETO or texto == EJEMPLOS
                  or texto.startswith("Ejercicio "))
        if not propia:
            if self.s.pag.titulo == EJEMPLOS:       # el capítulo sigue tras los ejemplos
                self.cierra()
                self.s.pag = self.s.pag.padre
            self._sube = 0
            return self.s.h(2, texto)
        self.cierra()
        self._sube = 1
        if texto in WIDGETS:
            resumen, fichero, ejercicios = WIDGETS[texto]
            self.s.pagina(texto, resumen, os.path.join(ICONOS, f"ow{fichero}.svg"))
            self._al_cerrar = lambda: self._ayuda(fichero, ejercicios)
        elif texto == EJEMPLOS:
            self.s.pagina(texto, "Cinco flujos completos, con su captura y para descargar "
                          "con sus datos.")
            self._al_cerrar = self._ejemplos
        else:
            self.s.pagina(texto, RETO.get(texto))

    def h3(self, texto):
        if self._sube is None:          # un capítulo que empieza por apartados pequeños
            self._sube = 1
        self.s.h(3 - self._sube, texto)

    def _ayuda(self, fichero, ejercicios):
        s = self.s
        s.h(2, "Practica con él")
        s.p(f"Lo usas en: {ejercicios}.")
        s.h(2, "Referencia completa")
        s.p("Es la ayuda que abre **F1** dentro de Orange.")
        ayuda(s, os.path.join(REPO, "doc", "widgets", fichero + ".rst"))

    def _ejemplos(self):
        s = self.s
        s.h(2, "Los cinco, uno a uno")
        s.p("También puedes descargarlos y abrirlos en Orange con **File → Open**. Hace falta "
            "tener instalado el add-on.")
        for flujo in sorted(f for f in os.listdir(TUTORIALES) if f.endswith(".ows")):
            ruta, nombre = os.path.join(TUTORIALES, flujo), flujo[:-4]
            esquema = ElementTree.parse(ruta).getroot()
            titulo = esquema.get("title").split(": ", 1)[1]
            titulo = re.sub(r"^\W*\w", lambda x: x[0].upper(), titulo)
            s.h(3, f"{nombre[0]}. {titulo}", referencia=False)
            s.p(esquema.get("description"))
            s.figura(os.path.join(self.imagenes, nombre + ".png"),
                     f"El lienzo del ejemplo {nombre[0]}.", numerada=False,
                     alt=f"Lienzo de Orange con el ejemplo «{titulo}», sus widgets y sus notas")
            s.descarga(ruta, "Descargar el flujo y sus datos")

    # --------------------------------------------------------- texto
    def parrafo(self, texto, color=None, **_):
        self.s.p(web(texto), nota=bool(color))

    def lista(self, *textos):
        self.s.puntos([web(t) for t in textos])

    def pasos(self, *textos, desde=1):
        self.s.pasos([(web(x[0]), [web(y) for y in x[1:]]) if isinstance(x, (list, tuple))
                      else web(x) for x in textos], desde)

    leyenda = pasos

    def codigo(self, *lineas):
        self.s.codigo("\n".join(lineas))

    def aviso(self, tipo, *textos, titulo=None):
        tono, rotulo = self.TONOS[tipo]
        self.s.caja(tono, titulo or rotulo, *[
            [web(y) for y in x] if isinstance(x, (list, tuple)) else web(x) for x in textos])
        if tipo == "objetivo" and not self.s.pag.resumen:
            self.s.pag.resumen = plano(web(textos[0]))

    def tabla(self, cabecera, filas, anchos, **_):
        self.s.tabla(cabecera, [[web(str(x)) for x in f] for f in filas])
        if "`ejercicio1.ows`" in str(filas):
            self.s.descarga(carpeta_en_zip(EJERCICIOS, os.path.join(self.tmp, "ejercicios.zip")),
                            "Descargar la carpeta de ejercicios")

    def fichas(self, elementos):
        self.s.iconos([(os.path.join(ICONOS, os.path.basename(i)[6:-4] + ".svg"),
                        f"[{n}]({n.replace(' ', '_')})", web(t)) for i, n, t in elementos])

    def datos_ejercicio(self, *pares):
        self.s.ficha([(k + ":", v) for k, v in pares])
        self.s.descarga(os.path.join(EJERCICIOS, dict(pares)["Resuelto"]),
                        "Descargar los datos y el flujo resuelto")

    # ------------------------------------------------------ imágenes
    def figura(self, ruta, ancho, pie, alt=None):
        nombre = os.path.basename(ruta)[:-4]
        if nombre in ESQUEMAS:
            self.s.figura(os.path.join(ASSETS, nombre + ".svg"), web(pie), alt, borde=False)
        else:
            self.s.figura(ruta, web(pie), alt, ancho=ancho * CM, borde=not nombre.startswith("g_"))


def main():
    imagenes = os.path.abspath(sys.argv[1])
    salida = sys.argv[2] if len(sys.argv) > 2 else os.path.join(REPO, "docs")
    with tempfile.TemporaryDirectory() as tmp:
        m = ManualWeb(salida, imagenes, tmp)
        contenido.contenido(m, imagenes)
        m.cierra()
        print("web:", len(m.s.paginas) + 1, "páginas,", m.s.nfig, "figuras del manual en",
              os.path.relpath(m.s.escribe(), REPO))


if __name__ == "__main__":
    main()
