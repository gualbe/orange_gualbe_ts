# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Gualberto Asencio Cortés
# Part of orange_gualbe_ts. See the LICENSE and NOTICE files for details.
"""Construye y ejecuta flujos reales de Orange sin abrir ventanas, y captura el
lienzo y los widgets. Lo usa ejercicios.py.

Se apoya en tests/comun.py: código de este repo y ajustes de los widgets en una
carpeta temporal, para no leer ni escribir los del usuario."""
import os
import sys
import time

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if sys.platform == "darwin":
    os.environ.setdefault("QT_QPA_PLATFORM", "cocoa")   # aspecto nativo
sys.path.insert(0, os.path.join(REPO, "tests"))
import comun  # noqa: E402,F401

from AnyQt.QtCore import QCoreApplication, QEvent, QPoint, QRectF, Qt  # noqa: E402
from AnyQt.QtGui import QColor, QFont, QImage, QPainter, QPen  # noqa: E402
from AnyQt.QtWidgets import QApplication, QWidget  # noqa: E402

app = QApplication.instance() or QApplication([])
if hasattr(app.styleHints(), "setColorScheme"):
    app.styleHints().setColorScheme(Qt.ColorScheme.Light)

from orangecanvas.registry.qt import QtWidgetRegistry  # noqa: E402
from orangecanvas.document.schemeedit import SchemeEditWidget  # noqa: E402
from orangewidget.workflow.widgetsscheme import WidgetsScheme  # noqa: E402
from Orange.canvas.config import Config  # noqa: E402
from Orange.widgets.utils.filedialogs import RecentPath  # noqa: E402
from Orange.widgets.data.owfile import OWFile  # noqa: E402

OWFile.UserAdviceMessages = []      # taparían la captura

EJERCICIOS = os.path.join(REPO, "manual", "ejercicios")
COLOR = QColor("#1F6F6F")

registro = QtWidgetRegistry()
Config().widget_discovery(registro).run(Config().widgets_entry_points())
WIDGETS = {}
for d in registro.widgets():
    # el nombre puede repetirse en otro add-on: manda el primero, el de Orange
    WIDGETS.setdefault(d.name, d)


def esperar(segundos=0.0, hasta=None, limite=90):
    fin, tope = time.time() + segundos, time.time() + limite
    while time.time() < fin or (hasta is not None and not hasta()):
        app.processEvents()
        # los controles eliminados con deleteLater() seguirían a la vista
        QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)
        time.sleep(0.005)
        if time.time() > tope:
            raise TimeoutError("el flujo no termina")


class Flujo:
    """Un flujo de Orange: `pon` añade un widget y `une` conecta dos."""

    def __init__(self, titulo, descripcion):
        self.scheme = WidgetsScheme(title=titulo, description=descripcion)
        self.scheme.set_runtime_env("basedir", EJERCICIOS)
        self.scheme.widget_manager.set_creation_policy(
            self.scheme.widget_manager.Immediate)
        self.scheme.signal_manager.start()
        self.nodos, self.w, self.editor = {}, {}, None

    def pon(self, clave, nombre, x, y, titulo=None):
        nodo = self.scheme.new_node(WIDGETS[nombre], title=titulo or nombre,
                                    position=(x, y))
        widget = self.scheme.widget_for_node(nodo)
        self.nodos[clave], self.w[clave] = nodo, widget
        esperar(0.05)
        return widget

    def une(self, *enlaces):
        for origen, salida, destino, entrada in enlaces:
            self.scheme.new_link(self.nodos[origen], salida,
                                 self.nodos[destino], entrada)
        self.listo()

    def listo(self):
        """Espera a que no quede nada por propagar ni por calcular."""
        gestor = self.scheme.signal_manager

        def quieto():
            return (not gestor.pending_nodes() and not gestor.active_nodes()
                    and not any(getattr(w, "task", None) for w in self.w.values())
                    and not any(w.isInvalidated() or w.processingState
                                for w in self.w.values()))
        for _ in range(3):
            esperar(0.1, quieto)

    def fichero(self, clave, nombre, x, y, objetivo=None, titulo=None):
        """File con un fichero de la carpeta de los ejercicios."""
        w = self.pon(clave, "File", x, y, titulo or f"File ({nombre})")
        w.add_path(os.path.join(EJERCICIOS, nombre))
        w.source = w.LOCAL_FILE
        w.load_data()
        if objetivo:
            modelo = w.domain_editor.model()
            fila = [v[0] for v in modelo.variables].index(objetivo)
            assert modelo.setData(modelo.index(fila, 2), "target", Qt.EditRole)
            w.apply_domain_edit()
        self.listo()
        return w

    def guarda(self, nombre):
        """Escribe el .ows, con los ficheros localizados respecto a su carpeta."""
        previos = {}
        for clave, w in self.w.items():
            if w.name == "File":
                previos[clave] = list(w.recent_paths)
                w.recent_paths[:] = [
                    RecentPath("", "basedir", os.path.basename(p.abspath))
                    for p in w.recent_paths[:1]]
        self.scheme.sync_node_properties()
        with open(os.path.join(EJERCICIOS, nombre), "wb") as f:
            self.scheme.save_to(f, pretty=True, pickle_fallback=True)
        for clave, rutas in previos.items():
            self.w[clave].recent_paths[:] = rutas

    def lienzo(self, destino, escala=3):
        """Captura del lienzo."""
        editor = SchemeEditWidget()
        editor.setRegistry(registro)
        editor.setScheme(self.scheme)
        editor.resize(1400, 900)
        editor.setAttribute(Qt.WA_DontShowOnScreen)
        editor.show()
        esperar(0.4)
        escena = editor.scene()
        escena.clearSelection()
        esperar(0.1)
        zona = escena.itemsBoundingRect().adjusted(-12, -10, 12, 10)
        imagen = QImage(int(zona.width() * escala), int(zona.height() * escala),
                        QImage.Format_RGB32)
        imagen.fill(Qt.white)
        p = QPainter(imagen)
        p.setRenderHints(QPainter.Antialiasing | QPainter.TextAntialiasing
                         | QPainter.SmoothPixmapTransform)
        escena.render(p, QRectF(imagen.rect()), zona)
        p.end()
        imagen.save(destino)
        editor.hide()
        self.editor = editor    # vive tanto como el flujo

    def cierra(self):
        self.scheme.signal_manager.stop()
        self.scheme.clear()
        esperar(0.1)


def captura(widget, destino, tamaño=None, marcas=(), recorte=None, espera=0.7):
    """Captura de un widget. `marcas`: controles que se numeran 1, 2, 3…, cada
    uno como control o (control, dx, dy) desde su esquina superior izquierda; un
    dx negativo cuenta desde la derecha y dy None es la mitad de la altura."""
    widget.setAttribute(Qt.WA_DontShowOnScreen)
    widget.show()
    if tamaño:
        esperar(0.1)
        widget.resize(*tamaño)
    esperar(espera)
    imagen = widget.grab().toImage()
    r = imagen.devicePixelRatio()
    p = QPainter(imagen)
    p.setRenderHint(QPainter.Antialiasing)
    for n, marca in enumerate(marcas, 1):
        control, dx, dy = marca if isinstance(marca, tuple) else (marca, 0, None)
        if dy is None:
            dy = control.height() / 2
        if dx < 0:
            dx += control.width()
        punto = control.mapTo(widget, QPoint(0, 0))
        x, y = max(punto.x() + dx, 12), max(punto.y() + dy, 12)
        circulo = QRectF(x - 10, y - 10, 20, 20)
        p.setPen(QPen(QColor("white"), 2))
        p.setBrush(COLOR)
        p.drawEllipse(circulo)
        p.setPen(QColor("white"))
        fuente = QFont("Helvetica")
        fuente.setPixelSize(12)
        fuente.setBold(True)
        p.setFont(fuente)
        p.drawText(circulo, Qt.AlignCenter, str(n))
    p.end()
    if recorte:
        x, y, ancho, alto = (int(v * r) for v in recorte)
        imagen = imagen.copy(x, y, ancho, alto)
    imagen.save(destino)
    widget.hide()
    return imagen.width() / r, imagen.height() / r


def control(widget, tipo, texto=None, n=0):
    """El n-ésimo control de ese tipo, por su texto si se da."""
    hallados = [c for c in widget.findChildren(tipo)
                if texto is None or texto in
                (c.title() if hasattr(c, "title") else c.text())]
    return hallados[n]


def tabla(datos, filas=None, columnas=None):
    """Valores de una tabla de Orange como textos, para el manual."""
    todas = datos.domain.variables + datos.domain.metas
    elegidas = [datos.domain[c] for c in columnas] if columnas else todas
    return [[v.name for v in elegidas]] + [
        [str(datos[i][v]) for v in elegidas]
        for i in (filas if filas is not None else range(len(datos)))]
