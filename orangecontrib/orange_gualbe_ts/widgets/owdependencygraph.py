# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Gualberto Asencio Cortés
# Part of orange_gualbe_ts. See the LICENSE and NOTICE files for details.
#
# Replaces the Variable Dependency Graph widget of TimeFeatures-Orange, by
# Alejandro Rivas García and Francesc Rodríguez Díaz (GPL-3.0-or-later), whose
# idea and input table it keeps. The implementation is new.

import math
from collections import Counter
from html import escape

import numpy as np
import scipy.sparse as sp

from AnyQt.QtCore import QEvent, QPointF, QRectF, QSize, Qt, \
    pyqtSignal as Signal
from AnyQt.QtGui import QBrush, QColor, QFont, QFontMetricsF, QPainter, \
    QPainterPath, QPalette, QPen, QPolygonF
from AnyQt.QtWidgets import QApplication, QComboBox, QFrame, QGraphicsItem, \
    QGraphicsScene, QGraphicsView, QSizePolicy, QStyleOptionGraphicsItem, \
    QTextBrowser

from orangewidget.utils.combobox import ComboBoxSearch

from Orange.data import ContinuousVariable, DiscreteVariable, Domain, \
    StringVariable, Table
from Orange.widgets import gui
from Orange.widgets.settings import Setting
from Orange.widgets.utils.widgetpreview import WidgetPreview
from Orange.widgets.widget import OWWidget, Input, Output, Msg

from orangecontrib.orange_gualbe_ts.dependencies import (
    DependencyGraph, layout, reachable)
from orangecontrib.orange_gualbe_ts.timefeatures import read_definitions

try:
    from orangecontrib.network import Network
    from orangecontrib.network.network.base import DirectedEdges
except Exception:   # pylint: disable=broad-except
    Network = None  # Orange3-Network es opcional: si falta o falla, sin salida

TEXT = QColor("#24292F")
MUTED = QColor("#57606A")
ORIGINAL = QColor("#A9DCDC"), QColor("#3EA6A6")
DERIVED = QColor("#FFFFFF"), QColor("#8A949E")
FAILED = QColor("#FBE3E1"), QColor("#D9534F")
SELECTED = QColor("#FFF3C4"), QColor("#24292F")
EDGE = QColor("#8A949E")
UPSTREAM = QColor("#2F7FD0")        # de qué depende
DOWNSTREAM = QColor("#E07B16")      # a qué alimenta

# por debajo de estas escalas los textos no se leen: no se dibujan
DETAIL_SCALE = 0.45
NAME_SCALE = 0.18
MAX_NAME, MAX_EXPRESSION = 200., 210.
MAX_LISTED = 60
NORMAL, DIMMED, SOURCE, TARGET, CHOSEN = range(5)


def faded(color, background):
    """`color` casi del color del fondo. En las flechas hace de transparencia:
    muchas comparten recorrido, y superpuestas se oscurecerían."""
    return QColor(*(round(0.15 * a + 0.85 * b) for a, b in zip(
        color.getRgb()[:3], background.getRgb()[:3])))


def scale_of(painter):
    return QStyleOptionGraphicsItem.levelOfDetailFromTransform(
        painter.worldTransform())


class NodeItem(QGraphicsItem):
    """Una variable: redondeada si es original y rectangular si es derivada."""

    def __init__(self, index, node, fonts, full_name=False):
        super().__init__()
        self.index = index
        self.node = node
        self.state = NORMAL
        self.fonts = fonts
        (name_font, name_metrics), (small_font, small_metrics) = fonts
        self.name = node.name if full_name else name_metrics.elidedText(
            node.name, Qt.ElideMiddle, MAX_NAME)
        detail = node.expression
        if node.members:
            detail = "doble clic para desplegar"
        self.detail = small_metrics.elidedText(
            detail, Qt.ElideRight, MAX_EXPRESSION)
        width = max(name_metrics.horizontalAdvance(self.name),
                    small_metrics.horizontalAdvance(self.detail), 40)
        height = name_metrics.height() \
            + (small_metrics.height() if self.detail else 0)
        self.size = (math.ceil(width) + 22., math.ceil(height) + 10.)
        self.setZValue(2)
        tip = [node.name]
        if node.original:
            tip.append("Variable original")
        elif node.members:
            names = [m.name for m in node.members]
            tip.append(", ".join(names[:12]) + (
                f" y {len(names) - 12} más" if len(names) > 12 else ""))
        else:
            tip[0] += " := " + node.expression
        if node.error:
            tip.append("No se puede calcular: " + node.error)
        self.setToolTip("<br>".join(map(escape, tip)))

    @property
    def rect(self):
        width, height = self.size
        return QRectF(-width / 2, -height / 2, width, height)

    def boundingRect(self):
        margin = 8 if self.node.members else 3
        return self.rect.adjusted(-3, -3, margin, margin)

    def paint(self, painter, *_):
        node, rect = self.node, self.rect
        fill, line = ORIGINAL if node.original else \
            FAILED if node.error else DERIVED
        width = 1.4
        if self.state == CHOSEN:
            (fill, line), width = SELECTED, 2.6
        elif self.state in (SOURCE, TARGET):
            line = UPSTREAM if self.state == SOURCE else DOWNSTREAM
            width = 2.4
        pen = QPen(line, width)
        if node.error:
            pen.setStyle(Qt.DashLine)
        painter.setPen(pen)
        painter.setBrush(fill)
        radius = rect.height() / 2 if node.original else 4
        if node.members:        # un montón de variables
            for offset in (5, 2.5):
                painter.drawRoundedRect(
                    rect.translated(offset, offset), radius, radius)
        painter.drawRoundedRect(rect, radius, radius)
        scale = scale_of(painter)
        if scale < NAME_SCALE:
            return
        (name_font, name_metrics), (small_font, small_metrics) = self.fonts
        top = rect.adjusted(6, 5, -6, 0)
        top.setHeight(name_metrics.height())
        if not self.detail or scale < DETAIL_SCALE:
            top = rect
        painter.setPen(TEXT)
        painter.setFont(name_font)
        painter.drawText(top, int(Qt.AlignCenter), self.name)
        if self.detail and scale >= DETAIL_SCALE:
            painter.setPen(MUTED)
            painter.setFont(small_font)
            painter.drawText(
                QRectF(rect.left(), top.bottom(), rect.width(),
                       small_metrics.height()),
                int(Qt.AlignCenter), self.detail)


class EdgeItem(QGraphicsItem):
    """Flecha desde la variable que se usa hasta la que se calcula."""

    ARROW = 9.

    def __init__(self, edge, source, target, route, label_width, font, colors):
        super().__init__()
        self.edge = edge
        self.state = NORMAL
        self.font, metrics = font
        self.label = edge.label
        self.label_visible = True
        self.text_color, self.background = colors
        start = source.pos() + QPointF(source.size[0] / 2, 0)
        end = target.pos() - QPointF(target.size[0] / 2, 0)
        tail = QPointF(self.ARROW, 0)
        if route is None:               # se define a partir de sí misma
            half = QPointF(0, target.size[1] / 2 - 4)
            start, end, tail = start - half, start + half, -tail
            self.path = QPainterPath(start)
            self.path.cubicTo(start + QPointF(50, 0), end + QPointF(50, 0),
                              end - tail)
            middle = self.path.pointAtPercent(0.5)
        else:
            points = [QPointF(*point) for point in route.points]
            middle = QPointF(*route.label)
            self.path = QPainterPath(start)
            if route.back:
                self._polyline([start, *points, end - tail])
            else:
                for first, last in zip(points[::2], points[1::2]):
                    self.path.lineTo(first)
                    bend = QPointF((last.x() - first.x()) / 2, 0)
                    self.path.cubicTo(first + bend, last - bend, last)
                if end.x() - tail.x() > points[-1].x():
                    self.path.lineTo(end - tail)
        side = QPointF(0, self.ARROW * 0.45)
        self.arrow = QPolygonF([end, end - tail - side, end - tail + side])
        self.label_rect = QRectF(middle.x() - label_width / 2,
                                 middle.y() - metrics.height() / 2,
                                 label_width, metrics.height())
        self.bounds = (self.path.boundingRect() | self.arrow.boundingRect()
                       | self.label_rect).adjusted(-3, -3, 3, 3)
        self.setZValue(0)

    def _polyline(self, points, radius=10.):
        """Tramos rectos con las esquinas redondeadas."""
        for before, corner, after in zip(points, points[1:], points[2:]):
            for other, draw in ((before, self.path.lineTo), (after, None)):
                way = other - corner
                length = math.hypot(way.x(), way.y())
                near = corner + way * (min(radius, length / 2) / length) \
                    if length else corner
                if draw is not None:
                    draw(near)
                else:
                    self.path.quadTo(corner, near)
        self.path.lineTo(points[-1])

    def boundingRect(self):
        return self.bounds

    def shape(self):        # las aristas no se pinchan
        return QPainterPath()

    def paint(self, painter, *_):
        color = {SOURCE: UPSTREAM, TARGET: DOWNSTREAM}.get(self.state, EDGE)
        marked = self.state in (SOURCE, TARGET)
        text_color = color if marked else self.text_color
        if self.state == DIMMED:
            color = faded(color, self.background)
            text_color = faded(text_color, self.background)
        painter.setPen(QPen(color, 2.2 if marked else 1.3))
        painter.setBrush(Qt.NoBrush)
        painter.drawPath(self.path)
        painter.setPen(Qt.NoPen)
        painter.setBrush(color)
        painter.drawPolygon(self.arrow)
        if self.label_visible and scale_of(painter) >= DETAIL_SCALE:
            painter.setBrush(self.background)
            painter.drawRect(self.label_rect)
            painter.setPen(text_color)
            painter.setFont(self.font)
            painter.drawText(self.label_rect, int(Qt.AlignCenter), self.label)


class GraphScene(QGraphicsScene):
    def __init__(self, graph, font, text_color, background, labels=True):
        super().__init__()
        self.graph = graph
        bold, small = QFont(font), QFont(font)
        bold.setBold(True)
        small.setPointSizeF(max(font.pointSizeF() * 0.85, 7))
        fonts = [(f, QFontMetricsF(f)) for f in (bold, small)]
        self.setBackgroundBrush(QBrush(background))
        self.nodes = [NodeItem(i, n, fonts) for i, n in enumerate(graph.nodes)]
        # dos nombres largos que recortados quedarían iguales van enteros
        shown = Counter(item.name for item in self.nodes)
        self.nodes = [
            NodeItem(item.index, item.node, fonts, full_name=True)
            if shown[item.name] > 1 else item for item in self.nodes]
        metrics = fonts[1][1]
        widths = [metrics.horizontalAdvance(e.label) + 8 for e in graph.edges]
        places, routes = layout(
            graph, [item.size for item in self.nodes], widths)
        for item, place in zip(self.nodes, places):
            item.setPos(*place)
        self.edges = [
            EdgeItem(e, self.nodes[e.source], self.nodes[e.target], route, width,
                     fonts[1], (text_color, background))
            for e, route, width in zip(graph.edges, routes, widths)]
        self.parents, self.children = graph.neighbours()
        self.set_labels_visible(labels)
        for item in self.edges + self.nodes:
            self.addItem(item)
        self.setSceneRect(self.itemsBoundingRect().adjusted(-20, -20, 20, 20))

    def set_labels_visible(self, visible):
        for item in self.edges:
            item.label_visible = visible
        self.update()

    def highlight(self, index):
        """Marca de qué depende y a qué alimenta un nodo (None: ninguno)."""
        if index is None:
            before, after = set(), set()
        else:
            before = reachable(index, self.parents)
            after = reachable(index, self.children)
        for i, item in enumerate(self.nodes):
            self._set_state(
                item, NORMAL if index is None else CHOSEN if i == index
                else SOURCE if i in before else TARGET if i in after
                else DIMMED)
        before, after = before | {index}, after | {index}
        for item in self.edges:
            edge = item.edge
            self._set_state(
                item, NORMAL if index is None
                else SOURCE if edge.source in before and edge.target in before
                else TARGET if edge.source in after and edge.target in after
                else DIMMED)

    @staticmethod
    def _set_state(item, state):
        if item.state != state:
            item.state = state
            if isinstance(item, EdgeItem):
                item.setZValue(0 if state == DIMMED
                               else 1 if state in (SOURCE, TARGET) else 0.5)
            else:
                item.setOpacity(0.15 if state == DIMMED else 1)
            item.update()


class GraphView(QGraphicsView):
    """Rueda o pellizco: acercar; arrastrar: mover; clic: elegir."""

    nodeClicked = Signal(object)        # posición del nodo o None
    nodeDoubleClicked = Signal(int)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setRenderHints(QPainter.Antialiasing | QPainter.TextAntialiasing)
        self.setDragMode(QGraphicsView.ScrollHandDrag)
        self.setTransformationAnchor(QGraphicsView.AnchorUnderMouse)
        self.setFrameShape(QFrame.StyledPanel)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.viewport().setCursor(Qt.ArrowCursor)
        self._pressed = None
        self.fitted = True      # mientras el usuario no cambie la vista

    def zoom(self, factor):
        scale = self.transform().m11()
        factor = min(max(scale * factor, 0.02), 4.) / scale
        self.scale(factor, factor)
        self.fitted = False

    def fit(self):
        scene = self.scene()
        if scene is None or scene.sceneRect().isEmpty():
            return
        rect, area = scene.sceneRect(), self.viewport().size()
        scale = min(area.width() / rect.width(), area.height() / rect.height(),
                    1.2)
        self.resetTransform()
        self.scale(scale, scale)
        self.centerOn(rect.center())
        self.fitted = True

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if self.fitted:
            self.fit()

    def wheelEvent(self, event):
        delta = event.angleDelta().y()
        if delta:
            self.zoom(1.0015 ** delta)
        event.accept()

    def viewportEvent(self, event):
        if event.type() == QEvent.NativeGesture \
                and event.gestureType() == Qt.ZoomNativeGesture:
            self.zoom(1 + event.value())
            return True
        return super().viewportEvent(event)

    def _node_at(self, pos):
        item = self.itemAt(pos)
        return item.index if isinstance(item, NodeItem) else None

    def mousePressEvent(self, event):
        self._pressed = event.pos() if event.button() == Qt.LeftButton else None
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        super().mouseMoveEvent(event)
        if event.buttons() & Qt.LeftButton:
            self.fitted = False

    def mouseReleaseEvent(self, event):
        super().mouseReleaseEvent(event)
        self.viewport().setCursor(Qt.ArrowCursor)
        pressed, self._pressed = self._pressed, None
        if pressed is not None and (event.pos() - pressed).manhattanLength() \
                < QApplication.startDragDistance():
            self.nodeClicked.emit(self._node_at(event.pos()))

    def mouseDoubleClickEvent(self, event):
        index = self._node_at(event.pos())
        if index is None:
            self.fit()
        else:
            self.nodeDoubleClicked.emit(index)


class OWDependencyGraph(OWWidget):
    name = "Grafo de Dependencias de Variables"
    description = ("Dibuja de qué variables depende cada variable de una "
                   "tabla de definiciones, y en qué instantes.")
    icon = "icons/owdependencygraph.svg"
    priority = 14
    keywords = ("variable dependency graph, dependencias, red, network, "
                "retardos, definiciones, series temporales")
    replaces = ["timefeatures.widgets.owvardependencygraph."
                "owvardependencygraph"]

    class Inputs:
        definitions = Input("Variable Definitions", Table)

    class Outputs:
        if Network is not None:
            network = Output("Network", Network)

    class Error(OWWidget.Error):
        definitions_table = Msg("{}")

    class Warning(OWWidget.Warning):
        invalid_definitions = Msg("Definiciones con errores: {}")
        unlisted_variables = Msg(
            "Variables que se usan y no están en la tabla: {}")

    group_lags = Setting(True)
    show_labels = Setting(True)
    selected_name = Setting("", schema_only=True)

    graph_name = "export_scene"     # QGraphicsScene

    def __init__(self):
        super().__init__()
        # unos ajustes dañados no pueden impedir que se abra el widget
        if not isinstance(self.selected_name, str):
            self.selected_name = ""
        self.group_lags = self.group_lags if isinstance(self.group_lags, bool) \
            else True
        self.show_labels = self.show_labels \
            if isinstance(self.show_labels, bool) else True
        self.graph = DependencyGraph()      # todas las variables
        self.shown = self.graph             # con los retardos agrupados
        self.expanded = set()
        self.scene = None

        box = gui.vBox(self.controlArea, "Variable")
        self.variable_combo = ComboBoxSearch(
            toolTip="Escribe para buscar una variable.")
        self.variable_combo.setMinimumContentsLength(20)
        self.variable_combo.setSizeAdjustPolicy(
            QComboBox.AdjustToMinimumContentsLengthWithIcon)
        self.variable_combo.activated.connect(self._on_combo)
        box.layout().addWidget(self.variable_combo)
        self.details = QTextBrowser(openLinks=False)
        self.details.setMinimumSize(240, 160)
        self.details.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Expanding)
        self.details.anchorClicked.connect(
            lambda url: self._select_name(self._links[int(url.fragment())]))
        self._links = []
        box.layout().addWidget(self.details)

        box = gui.vBox(self.controlArea, "Vista")
        gui.checkBox(
            box, self, "group_lags", "Agrupar los retardos de cada variable",
            callback=self._on_grouping,
            tooltip="Reúne en un nodo los retardos de una variable que no usa "
                    "ninguna otra. Doble clic en el grupo para desplegarlo.")
        gui.checkBox(
            box, self, "show_labels", "Mostrar los retardos en las flechas",
            callback=lambda: self.scene is None
            or self.scene.set_labels_visible(self.show_labels))
        buttons = gui.hBox(box)
        for text, tip, callback in (
                ("–", "Alejar", lambda: self.view.zoom(1 / 1.3)),
                ("Ajustar", "Ver el grafo completo", lambda: self.view.fit()),
                ("+", "Acercar", lambda: self.view.zoom(1.3))):
            gui.button(buttons, self, text, tooltip=tip, callback=callback,
                       autoDefault=False)
        gui.widgetLabel(box, _legend())

        self.view = GraphView()
        self.view.nodeClicked.connect(self._on_clicked)
        self.view.nodeDoubleClicked.connect(self._on_double_clicked)
        self.mainArea.layout().addWidget(self.view)
        self._draw()

    def sizeHint(self):
        return QSize(1000, 640)

    # ------------------------------------------------------------------
    # Entrada y salida
    # ------------------------------------------------------------------
    @Inputs.definitions
    def set_definitions(self, table):
        self.clear_messages()
        rows = []
        if table is not None:
            try:
                rows = read_definitions(table)
            except ValueError as ex:
                self.Error.definitions_table(str(ex))
        self.graph = graph = DependencyGraph.from_definitions(rows)
        self.expanded = set()
        failed = [n for n in graph.nodes if n.error] + graph.repeated
        if failed:
            self.Warning.invalid_definitions("\n".join(
                [_listing([d.name or "(sin nombre)" for d in failed], 5)]
                + [f"{d.name or '(sin nombre)'}: {d.error}" for d in failed[:10]]))
        if graph.unlisted:
            self.Warning.unlisted_variables(_listing(graph.unlisted, 10))
        self.variable_combo.clear()
        self.variable_combo.addItems([
            "Buscar una variable…", *(n.name for n in graph.nodes)])
        self._draw()
        if Network is not None:
            self.Outputs.network.send(
                _network(graph) if graph.nodes else None)

    # ------------------------------------------------------------------
    # Dibujo
    # ------------------------------------------------------------------
    def _draw(self):
        self.shown = self.graph.grouped(self.expanded) if self.group_lags \
            else self.graph
        palette = self.view.palette()
        previous, self.scene = self.scene, GraphScene(
            self.shown, self.font(), palette.color(QPalette.Text),
            palette.color(QPalette.Base), self.show_labels)
        self.view.setScene(self.scene)
        if previous is not None:
            previous.deleteLater()
        self.view.fit()
        self._show_selection()

    @property
    def export_scene(self):
        """El grafo entero a tamaño natural, con los colores de impresión:
        es lo que se guarda como imagen y va al informe."""
        scene = GraphScene(self.shown, self.font(), TEXT, QColor(Qt.white),
                           self.show_labels)
        scene.highlight(self._selected_index())
        rect = scene.sceneRect()
        # un grafo de miles de variables daría una imagen inmanejable
        scale = min(1., 10000 / max(rect.width(), rect.height(), 1),
                    math.sqrt(3e7 / max(rect.width() * rect.height(), 1)))
        if scale < 1:
            for item in scene.nodes + scene.edges:
                item.setPos(item.pos() * scale)
                item.setScale(scale)
            scene.setSceneRect(scene.itemsBoundingRect())
        return scene

    def _selected_index(self):
        """Nodo de la variable elegida, o del grupo en el que está."""
        if not self.selected_name:
            return None
        for index, node in enumerate(self.shown.nodes):
            if node.name == self.selected_name \
                    or any(m.name == self.selected_name for m in node.members):
                return index
        return None

    def _on_grouping(self):
        self.expanded = set()
        self._draw()

    def _on_clicked(self, index):
        self._select_name("" if index is None else self.shown.nodes[index].name,
                          center=False)

    def _on_double_clicked(self, index):
        node = self.shown.nodes[index]
        if node.members:
            parents, _ = self.shown.neighbours()
            self.expanded.add(self.shown.nodes[parents[index][0]].name)
            self._draw()

    def _on_combo(self, index):
        if index > 0:
            self._select_name(self.variable_combo.itemText(index))

    def _select_name(self, name, center=True):
        self.selected_name = name
        self._show_selection()
        index = self._selected_index()
        if center and index is not None:
            item = self.scene.nodes[index]
            if self.view.transform().m11() < DETAIL_SCALE:
                self.view.resetTransform()
                self.view.fitted = False
            self.view.centerOn(item)

    def _show_selection(self):
        index = self._selected_index()
        self.scene.highlight(index)
        combo = self.variable_combo
        combo.setCurrentIndex(max(combo.findText(
            self.selected_name, Qt.MatchExactly | Qt.MatchCaseSensitive), 0)
            if index is not None else 0)
        self._links = []
        self.details.setHtml(self._describe(index))

    # ------------------------------------------------------------------
    # Textos
    # ------------------------------------------------------------------
    def _describe(self, index):
        if index is None:
            nodes = self.graph.nodes
            if not nodes:
                return "Conecta la tabla de definiciones del Constructor de " \
                       "Variables Temporales."
            original = sum(n.original for n in nodes)
            return f"<p>Originales: {original}<br>Derivadas: " \
                   f"{len(nodes) - original}</p><p>Pincha una variable para ver de cuáles " \
                   f"depende y a cuáles alimenta.</p>"

        # si es un grupo, con los nombres de las variables que contiene
        graph, names = self.graph, [n.name for n in self.graph.nodes]
        if self.selected_name not in names:
            node = self.shown.nodes[index]
            return f"<p><b>{escape(node.name)}</b></p>" + self._section(
                "Contiene", [names.index(m.name) for m in node.members], {}, 0)
        index = names.index(self.selected_name)
        node = graph.nodes[index]
        text = [f"<p><b>{escape(node.name)}</b><br>"]
        text.append("Variable original" if node.original
                    else f"<code>{escape(node.expression)}</code>")
        text.append("</p>")
        if node.error:
            text.append(f'<p style="color: {FAILED[1].name()}">No se puede '
                        f"calcular: {escape(node.error)}</p>")
        parents, children = graph.neighbours()
        labels = {e.source: e.label for e in graph.edges if e.target == index}
        if not node.original:
            text.append(self._section(
                "Depende de", parents[index], labels,
                len(reachable(index, parents) - set(parents[index]))))
        labels = {e.target: e.label for e in graph.edges if e.source == index}
        text.append(self._section(
            "Alimenta a", children[index], labels,
            len(reachable(index, children) - set(children[index]))))
        return "".join(text)

    def _section(self, title, indices, labels, indirect):
        if not indices:
            return f"<p><b>{title}:</b> ninguna</p>"
        lines = []
        for index in indices[:MAX_LISTED]:
            name = self.graph.nodes[index].name
            lines.append(f'<a href="#{len(self._links)}">{escape(name)}</a>' + (
                f" ({escape(labels[index])})" if index in labels else ""))
            self._links.append(name)
        if len(indices) > MAX_LISTED:
            lines.append(f"… y {len(indices) - MAX_LISTED} más")
        if indirect:
            lines.append(f"<i>y, a través de ellas, {indirect} más</i>")
        return f"<p><b>{title} ({len(indices)}):</b><br>" \
               + "<br>".join(lines) + "</p>"

    def send_report(self):
        nodes = self.graph.nodes
        if not nodes:
            return
        original = sum(n.original for n in nodes)
        self.report_items([
            ("Variables originales", original),
            ("Variables derivadas", len(nodes) - original),
            ("Dependencias", len(self.graph.edges))])
        self.report_plot()
        if self._selected_index() is not None:
            self.report_caption(
                f"Variable elegida: {escape(self.selected_name)}. "
                "En azul, de qué depende; en naranja, a qué alimenta.")


def _listing(names, limit):
    text = ", ".join(names[:limit])
    return text + (f" y {len(names) - limit} más" if len(names) > limit else "")


def _legend():
    def line(color, symbol, text):
        return f'<tr><td><font color="{color.name()}">{symbol}</font></td>' \
               f"<td>&nbsp;{text}</td></tr>"
    return "<table>" + line(ORIGINAL[1], "●", "Variable original") \
        + line(DERIVED[1], "□", "Variable derivada") \
        + line(EDGE, "→", "De la que se usa a la que se calcula") \
        + line(UPSTREAM, "→", "De qué depende la elegida") \
        + line(DOWNSTREAM, "→", "A qué alimenta la elegida") + "</table>"


def _network(graph):
    """El grafo como red dirigida de Orange3-Network."""
    nodes = Table.from_numpy(
        Domain([], metas=[StringVariable("Variable"),
                          DiscreteVariable("Tipo", ("Original", "Derivada")),
                          StringVariable("Expresión")]),
        np.empty((len(graph.nodes), 0)),
        metas=np.array([[n.name, 0. if n.original else 1., n.expression]
                        for n in graph.nodes], dtype=object))
    nodes.name = "Variables"
    # en el orden de la matriz: Network empareja así los datos de las aristas
    edges = sorted(graph.edges, key=lambda e: (e.source, e.target))
    matrix = sp.csr_matrix(
        (np.ones(len(edges)),
         ([e.source for e in edges], [e.target for e in edges])),
        shape=(len(graph.nodes),) * 2)
    data = Table.from_numpy(
        Domain([ContinuousVariable("Desde", 0), ContinuousVariable("Hasta", 0)],
               metas=[StringVariable("Retardo")]),
        np.array([e.rows for e in edges], dtype=float).reshape(-1, 2),
        metas=np.array([[e.label] for e in edges], dtype=object).reshape(-1, 1))
    return Network(nodes, DirectedEdges(matrix, data, "Dependencias"),
                   "Dependencias de variables")


if __name__ == "__main__":  # pragma: no cover
    WidgetPreview(OWDependencyGraph).run(Table.from_list(
        Domain([], metas=[StringVariable("Variable"),
                          StringVariable("Expression")]),
        [["Ventas", ""], ["Precio", ""],
         ["media", "mean(Ventas, -6, 0)"], ["cambio", "Ventas / media - 1"],
         ["ingresos", "Ventas * Precio"], ["previo", "shift(ingresos, -7)"]]
        + [[f"Ventas_t-{k}", f"shift(Ventas, -{k})"] for k in range(1, 25)]))
