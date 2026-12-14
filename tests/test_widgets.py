# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Gualberto Asencio Cortés
# Part of orange_gualbe_ts. See the LICENSE and NOTICE files for details.

"""Constructor de Variables Temporales y Grafo de Dependencias, sin pantalla."""
import gc
import importlib.util
import io
import os
import sys
import tempfile
import threading
import unittest
import weakref
from collections import namedtuple
from concurrent.futures import CancelledError
from unittest.mock import Mock, patch

import comun  # noqa: F401  (antes que Orange)

import numpy as np

from AnyQt.QtCore import QPoint, Qt
from AnyQt.QtTest import QTest
from orangecanvas.registry import WidgetRegistry
from orangecanvas.scheme import Scheme, compatible_channels
from orangecanvas.scheme.readwrite import literal_dumps, scheme_load
from orangewidget.io import PngFormat
from orangewidget.workflow.discovery import WidgetDiscovery

from Orange.data import ContinuousVariable, Domain, StringVariable, Table, \
    TimeVariable
from Orange.regression import LinearRegressionLearner
from Orange.widgets.tests.base import WidgetTest
from Orange.widgets.utils.concurrent import TaskState
from orangecontrib.timeseries import ARIMA, Timeseries, model_evaluation
from orangecontrib.timeseries.widgets.owtabletotimeseries import \
    OWTableToTimeseries

from orangecontrib.orange_gualbe_ts.timefeatures import read_definitions
from orangecontrib.orange_gualbe_ts.widgets import owdependencygraph, \
    owtimefeatures
from orangecontrib.orange_gualbe_ts.widgets.owdependencygraph import \
    OWDependencyGraph
from orangecontrib.orange_gualbe_ts.widgets.owlagvariables import OWLagVariables
from orangecontrib.orange_gualbe_ts.widgets.owregressionmodel import \
    OWRegressionModel
from orangecontrib.orange_gualbe_ts.widgets.owtimefeatures import OWTimeFeatures

NAN = np.nan
CON_NETWORK = importlib.util.find_spec("orangecontrib.network") is not None


def tabla(**columnas):
    return Table.from_numpy(
        Domain([ContinuousVariable(n) for n in columnas]),
        np.column_stack([np.asarray(c, dtype=float) for c in columnas.values()]))


def definiciones(*filas):
    return Table.from_list(
        Domain([], metas=[StringVariable("Variable"),
                          StringVariable("Expression")]), [list(f) for f in filas])


def lista(**expresiones):
    return [{"name": n, "expression": e, "meta": False}
            for n, e in expresiones.items()]


class TestConstructor(WidgetTest):
    def setUp(self):
        self.widget = self.create_widget(OWTimeFeatures)
        self.entradas, self.salidas = OWTimeFeatures.Inputs, OWTimeFeatures.Outputs
        self.datos = tabla(x=[1, 2, 3, 4], y=[5, 6, 7, 8])

    def salida(self):
        return self.get_output(self.salidas.data)

    def columna(self, nombre):
        return self.salida().get_column(nombre)

    def escribe(self, nombre, expresion):
        w = self.widget
        w._add_definition()
        w.name_edit.setText(nombre)
        w.name_edit.textEdited.emit(nombre)
        w.expression_edit.setText(expresion)
        w.expression_edit.textEdited.emit(expresion)

    def test_editar_y_aplicar(self):
        w = self.widget
        self.assertFalse(w.editor.isEnabled())
        self.send_signal(self.entradas.data, self.datos)
        self.assertIs(self.salida(), self.datos)
        self.escribe("a", "shift(x, -1)")
        self.assertTrue(w.Warning.stale_output.is_shown())
        self.assertIs(self.salida(), self.datos)
        w.apply_button.click()
        np.testing.assert_equal(self.columna("a"), [NAN, 1, 2, 3])
        self.assertFalse(w.Warning.stale_output.is_shown())
        self.assertIn("1 variable nueva", w.status_label.text())

        w._duplicate_definition()
        self.assertEqual([d["name"] for d in w.definitions], ["a", "a (1)"])
        w.meta_check.click()
        w.apply_button.click()
        self.assertEqual([v.name for v in self.salida().domain.metas], ["a (1)"])
        w._remove_definition()
        self.assertEqual([d["name"] for d in w.definitions], ["a"])
        w._clear_definitions()
        w.apply_button.click()
        self.assertIs(self.salida(), self.datos)
        self.assertFalse(w.editor.isEnabled())

    def test_nombres_nuevos(self):
        self.send_signal(self.entradas.data, tabla(X3=[1], x=[2]))
        self.widget._add_definition()
        self.widget._add_definition()
        self.assertEqual([d["name"] for d in self.widget.definitions],
                         ["X4", "X5"])

    def test_insertar(self):
        w = self.widget
        self.send_signal(self.entradas.data, Table.from_numpy(
            Domain([ContinuousVariable(n) for n in ("PM2.5", "a b", "a.b")]),
            np.ones((3, 3))))
        w._add_definition()
        combo = w.temporal_combo
        combo.setCurrentIndex(combo.findData("mean"))
        combo.activated.emit(combo.currentIndex())
        self.assertEqual(w.expression_edit.text(), "mean(, -2, 0)")
        w.variable_combo.activated.emit(1)
        self.assertEqual(w.expression_edit.text(), "mean(PM2_5, -2, 0)")
        self.assertEqual(w.definitions[0]["expression"], "mean(PM2_5, -2, 0)")
        w.expression_edit.selectAll()
        combo = w.function_combo
        combo.activated.emit(combo.findData("log"))
        self.assertEqual(w.expression_edit.text(), "log(mean(PM2_5, -2, 0))")
        w.expression_edit.clear()
        w.variable_combo.activated.emit(2)
        self.assertEqual(w.expression_edit.text(), "`a b`")

    def test_errores_visibles(self):
        w = self.widget
        w.definitions = lista(bien="x + 1", mal="x + noexiste", ciclo="ciclo * 2",
                              sintaxis="(x", x="y", vacia="log(-x)")
        self.send_signal(self.entradas.data, self.datos)
        salida = self.salida()
        self.assertEqual([v.name for v in salida.domain.attributes],
                         ["x", "y", "bien", "vacia"])
        mensaje = str(w.Error.invalid_definitions)
        for texto in ("mal: no existe la variable «noexiste»", "ciclo → ciclo",
                      "sintaxis: falta cerrar", "x: nombre repetido"):
            self.assertIn(texto, mensaje)
        self.assertIn("vacia", str(w.Warning.empty_variables))
        self.assertTrue(w.model.states[1][1])
        self.assertFalse(w.model.states[0][1])
        w.definitions = lista(bien="x + 1")
        w._refresh()
        w._apply()
        self.salida()
        self.assertFalse(w.Error.active)
        self.assertFalse(w.Warning.active)

    def test_señales_en_cualquier_orden(self):
        w = self.widget
        tabla_def = definiciones(("x", ""), ("y", "nan"), ("a", "shift(x, -1)"),
                                 ("lote", "shiftBatch(y, 2)"))
        esperado = ["x", "y", "a", "lote_y_t-1", "lote_y_t-2"]
        self.send_signal(self.entradas.definitions, tabla_def)
        self.assertIsNone(self.salida())
        self.send_signal(self.entradas.data, self.datos)
        self.assertEqual([v.name for v in self.salida().domain.attributes],
                         esperado)
        self.send_signal(self.entradas.definitions, None)
        self.assertIs(self.salida(), self.datos)
        self.assertEqual(w.model.rowCount(), 0)
        self.send_signal(self.entradas.definitions, tabla_def)
        self.assertEqual(len(self.salida().domain.attributes), 5)
        self.assertEqual(w.definitions, [])     # no se guardan como propias
        w._select_row(0)
        self.assertFalse(w.editor.isEnabled())
        w._duplicate_definition()
        self.assertEqual(w.definitions[0]["name"], "a (1)")
        self.send_signal(self.entradas.data, None)
        self.assertIsNone(self.salida())
        self.assertIsNone(self.get_output(self.salidas.definitions))
        self.send_signal(self.entradas.data, tabla(x=[7, 8], z=[0, 0]))
        np.testing.assert_equal(self.columna("a"), [NAN, 7])
        self.assertIn("«y»", str(w.Error.invalid_definitions))

    def teclea(self, texto):
        """Escribe en el editor como el usuario, si está habilitado."""
        w = self.widget
        self.assertTrue(w.editor.isEnabled())
        w.expression_edit.selectAll()
        QTest.keyClicks(w.expression_edit, texto)

    def test_editar_cuando_cambia_la_tabla(self):
        """Lo que se escribe no se pierde aunque llegue, cambie o se quite la
        tabla de definiciones."""
        w = self.widget
        w.definitions = lista(a="x + 1", b="x + 2")
        self.send_signal(self.entradas.data, self.datos)
        w._select_row(1)
        tabla_def = definiciones(("t1", "x"), ("t2", "y"))
        for i, nueva in enumerate((tabla_def, None, tabla_def)):
            self.send_signal(self.entradas.definitions, nueva)
            self.assertEqual(w.name_edit.text(), "b")
            self.teclea(f"x * {i}")
            self.assertEqual(w.definitions[1]["expression"], f"x * {i}")
            self.assertTrue(w.remove_button.isEnabled())
        self.send_signal(self.entradas.data, tabla(x=[1], z=[2]))
        self.teclea("x * 9")
        self.assertEqual(w.definitions, lista(a="x + 1", b="x * 9"))
        w._remove_definition()
        self.assertEqual(w.definitions, lista(a="x + 1"))

        # con una de la tabla elegida, el editor enseña la de la tabla nueva
        w._select_row(2)
        self.assertEqual(w.name_edit.text(), "t2")
        self.send_signal(self.entradas.definitions,
                         definiciones(("t1", "x"), ("otra", "y * 3")))
        self.assertEqual((w.name_edit.text(), w.expression_edit.text()),
                         ("otra", "y * 3"))
        self.assertFalse(w.editor.isEnabled())
        self.send_signal(self.entradas.definitions,
                         definiciones(("otra", "y * 4"), ("t1", "x")))
        self.assertEqual(w.expression_edit.text(), "y * 4")

    def test_abrir_con_definiciones_y_tabla(self):
        self.widget = w = self.create_widget(
            OWTimeFeatures, stored_settings={"definitions": lista(a="x")})
        self.send_signals([(self.entradas.data, self.datos),
                           (self.entradas.definitions, definiciones(("q", "y")))])
        self.teclea("x + 5")
        self.assertEqual(w.definitions, lista(a="x + 5"))

    def test_no_guarda_las_salidas_anteriores(self):
        w = self.widget
        w.definitions = lista(a="mean(x, -5, 0)")
        vivas = []
        for _ in range(8):
            self.send_signal(self.entradas.data, tabla(x=np.arange(50.)))
            vivas.append(weakref.ref(self.salida()))
        self.process_events()
        gc.collect()
        self.assertLessEqual(sum(v() is not None for v in vivas), 2)
        self.assertLessEqual(len(w.findChildren(TaskState)), 1)

    def test_meta_en_la_tabla(self):
        w = self.widget
        w.definitions = lista(a="x", m="x * 2")
        w.definitions[1]["meta"] = True
        self.send_signal(self.entradas.data, self.datos)
        self.salida()
        otro = self.create_widget(OWTimeFeatures)
        self.send_signal(self.entradas.data, self.datos, widget=otro)
        self.send_signal(self.entradas.definitions,
                         self.get_output(self.salidas.definitions), widget=otro)
        dominio = self.get_output(self.salidas.data, widget=otro).domain
        self.assertEqual([v.name for v in dominio.metas], ["m"])

    def test_aviso_de_flujo_del_original(self):
        w = self.widget
        aviso = w.Warning.original_workflow
        self.assertFalse(aviso.is_shown())
        w.setCaption("Time Features Constructor (1)")
        self.assertTrue(aviso.is_shown())
        self.send_signal(self.entradas.data, self.datos)
        self.assertTrue(aviso.is_shown())
        self.escribe("a", "x")
        self.assertFalse(aviso.is_shown())
        con_definiciones = self.create_widget(
            OWTimeFeatures, stored_settings={"definitions": lista(a="x")})
        con_definiciones.setCaption("Time Features Constructor")
        self.assertFalse(
            con_definiciones.Warning.original_workflow.is_shown())

    def test_tabla_de_definiciones_mala(self):
        self.send_signal(self.entradas.data, self.datos)
        self.send_signal(self.entradas.definitions, self.datos)
        self.assertTrue(self.widget.Error.definitions_table.is_shown())
        self.assertIs(self.salida(), self.datos)
        self.send_signal(self.entradas.definitions, None)
        self.assertFalse(self.widget.Error.definitions_table.is_shown())

    def test_ida_y_vuelta(self):
        w = self.widget
        w.definitions = lista(b="a * 2", a="shift(x, -1)", l="shiftBatch(y, 3)")
        self.send_signal(self.entradas.data, self.datos)
        primera = self.salida()
        tabla_def = self.get_output(self.salidas.definitions)
        otro = self.create_widget(OWTimeFeatures)
        self.send_signal(self.entradas.data, self.datos, widget=otro)
        self.send_signal(self.entradas.definitions, tabla_def, widget=otro)
        segunda = self.get_output(self.salidas.data, widget=otro)
        self.assertEqual(primera.domain, segunda.domain)
        np.testing.assert_equal(primera.X, segunda.X)
        # conectado también a los datos que ya las llevan
        self.send_signal(self.entradas.data, primera, widget=otro)
        self.assertIs(self.get_output(self.salidas.data, widget=otro), primera)
        self.assertFalse(otro.Error.active)
        self.assertEqual(
            read_definitions(self.get_output(self.salidas.definitions, widget=otro)),
            read_definitions(tabla_def))

    def test_guardar_y_reabrir(self):
        w = self.widget
        self.send_signal(self.entradas.data, self.datos)
        self.escribe("a", "mean(x, -1, 0)")
        ajustes = w.settingsHandler.pack_data(w)
        literal_dumps(ajustes)      # sin pickle en el .ows
        otro = self.create_widget(OWTimeFeatures, stored_settings=ajustes)
        self.assertEqual(otro.definitions, lista(a="mean(x, -1, 0)"))
        self.assertEqual(otro.name_edit.text(), "a")
        self.send_signal(self.entradas.data, self.datos, widget=otro)
        np.testing.assert_equal(self.get_output(
            self.salidas.data, widget=otro).get_column("a"), [1, 1.5, 2.5, 3.5])

    def test_ajustes_dañados(self):
        for valor in (None, 3, "texto", [1, {"name": 2}, {"name": "a"}],
                      [("a", "x")]):
            w = self.create_widget(OWTimeFeatures, stored_settings={
                "definitions": valor, "__version__": 4})
            self.assertEqual(w.definitions, [])

    def test_ajustes_del_original(self):
        Descriptor = namedtuple("ContinuousDescriptor",
                                "name expression number_of_decimals meta")
        w = self.create_widget(OWTimeFeatures, stored_settings={
            "descriptors": [Descriptor("a", "shift(x,-1)", 3, False),
                            Descriptor("l", "shiftBatch(y, 2)", 3, False),
                            Descriptor("l_y_t-1", "shift(y,-1)", 3, False),
                            Descriptor("l_y_t-2", "shift(y,-2)", 3, False)],
            "currentIndex": 2, "expressions_with_values": False,
            "context_settings": [], "__version__": 3})
        self.assertEqual(w.definitions,
                         lista(a="shift(x,-1)", l="shiftBatch(y, 2)"))

    def test_cancelar(self):
        w = self.widget
        dentro, salio = threading.Event(), threading.Event()

        def lento(data, definitions, order, check, progress):
            dentro.set()
            try:
                while True:
                    check()
            finally:
                salio.set()

        self.send_signal(self.entradas.data, self.datos)
        self.salida()
        w.definitions = lista(a="x + 1")
        w._refresh()
        real = owtimefeatures.add_features
        with patch.object(owtimefeatures, "add_features", lento):
            w._mark_stale()
            w.apply_button.click()
            self.assertTrue(dentro.wait(5))
            self.assertEqual(w.apply_button.text(), "Cancelar")
            w.apply_button.click()
            self.assertTrue(salio.wait(5))
            self.assertIsNone(w.task)
            self.assertNotIn("definiciones", str(w.Warning.stale_output))
            self.assertEqual(w.apply_button.text(), "Aplicar")
            self.assertIs(self.get_output(self.salidas.data), self.datos)
            # y unos datos nuevos cancelan el cálculo en marcha
            dentro.clear(), salio.clear()
            w.apply_button.click()
            self.assertTrue(dentro.wait(5))
            w.cancel()
            self.assertTrue(salio.wait(5))
        self.assertIs(real, owtimefeatures.add_features)
        self.send_signal(self.entradas.data, self.datos)
        np.testing.assert_equal(self.columna("a"), [2, 3, 4, 5])

        estado = Mock()
        estado.is_interruption_requested = Mock(side_effect=[False] * 3 + [True] * 9)
        with self.assertRaises(CancelledError):
            owtimefeatures.calculate(self.datos, w.analysis, w.order, estado)

    def test_editar_mientras_calcula(self):
        w = self.widget
        seguir = threading.Event()
        real = owtimefeatures.add_features

        def lento(*args):
            seguir.wait(5)
            return real(*args)

        w.definitions = lista(a="x + 1")
        with patch.object(owtimefeatures, "add_features", lento):
            self.send_signal(self.entradas.data, self.datos)
            w._select_row(0)
            w.name_edit.textEdited.emit("a")
            w.expression_edit.setText("x + 2")
            w.expression_edit.textEdited.emit("x + 2")
            self.assertEqual(w.apply_button.text(), "Aplicar")
            seguir.set()
            np.testing.assert_equal(self.columna("a"), [2, 3, 4, 5])
        self.assertTrue(w.Warning.stale_output.is_shown())
        self.assertEqual(read_definitions(
            self.get_output(self.salidas.definitions))[-1], ("a", "x + 1"))
        w.apply_button.click()
        np.testing.assert_equal(self.columna("a"), [3, 4, 5, 6])

    def test_fallo_inesperado(self):
        self.widget.definitions = lista(a="x + 1")
        with patch.object(owtimefeatures, "add_features",
                          side_effect=MemoryError):
            self.send_signal(self.entradas.data, self.datos)
            self.assertIsNone(self.salida())
        self.assertIn("memoria", str(self.widget.Error.calculation))

    def test_informe(self):
        self.widget.send_report()
        self.widget.definitions = lista(a="1 if x < 2 else 0")
        self.send_signal(self.entradas.data, self.datos)
        self.widget.report_html = ""
        self.widget.send_report()
        self.assertIn("1 if x &lt; 2 else 0", self.widget.report_html)


class TestGrafo(WidgetTest):
    def setUp(self):
        self.widget = self.create_widget(OWDependencyGraph)
        self.entrada = OWDependencyGraph.Inputs.definitions

    def aristas(self, *filas):
        self.send_signal(self.entrada, definiciones(*filas))
        g = self.widget.graph
        return {(g.nodes[e.source].name, g.nodes[e.target].name): e.label
                for e in g.edges}

    def test_etiquetas(self):
        for filas, esperado in (
                ([("a", "nan"), ("b", ""), ("c", "shift(b,-3)+shift(a, -1)")],
                 {("a", "c"): "t-1", ("b", "c"): "t-3"}),
                ([("a", ""), ("c", "shift(a,-1)+shift(a,-5)")],
                 {("a", "c"): "t-1, t-5"}),
                ([("a", ""), ("c", "mean(a,-24,0) - a")],
                 {("a", "c"): "t, mean [t-24, t]"}),
                ([("a", ""), ("c", "mean(shift(a, 2), -24, 0)")],
                 {("a", "c"): "mean [t-22, t+2]"}),
                ([("sum", ""), ("a", ""), ("c", "sum(a,-2,0)")],
                 {("a", "c"): "sum [t-2, t]"}),
                ([("sum", ""), ("c", "sum(sum,-2,0)")],
                 {("sum", "c"): "sum [t-2, t]"}),
                ([("PM2.5", ""), ("con espacio", ""),
                  ("c", "shift(PM2_5,-1) * con_espacio")],
                 {("PM2.5", "c"): "t-1", ("con espacio", "c"): "t"}),
                ([("a", ""), ("ab", ""), ("c", "ab + 1")], {("ab", "c"): "t"}),
                ([("c", "shift(a, 1)")], {("a", "c"): "t+1"}),
                ([("a", ""), ("l", "shiftBatch(a, 2)")],
                 {("a", "l_a_t-1"): "t-1", ("a", "l_a_t-2"): "t-2"}),
                ([("b", "a * 2"), ("a", "shift(x, -1)"), ("x", "")],
                 {("a", "b"): "t", ("x", "a"): "t-1"})):
            self.assertEqual(self.aristas(*filas), esperado, filas)
            self.assertFalse(self.widget.Warning.invalid_definitions.is_shown())

    def test_avisos(self):
        self.aristas(("x", ""), ("a", "b"), ("b", "a"), ("c", "(x"), ("c", "x"),
                     ("d", "otra"), ("e", "e + x"), ("f", "c + 1"))
        w = self.widget
        mensaje = str(w.Warning.invalid_definitions)
        for texto in ("a: se define", "c: falta cerrar", "c: nombre repetido"):
            self.assertIn(texto, mensaje)
        self.assertIn("otra", str(w.Warning.unlisted_variables))
        self.assertEqual(len(w.graph.nodes), 8)
        for nodo in w.graph.nodes:
            w._select_name(nodo.name)
            w.grab()
        self.send_signal(self.entrada, None)
        self.assertFalse(w.Warning.active)
        self.assertEqual(w.graph.nodes, [])

    def test_tabla_mala(self):
        self.send_signal(self.entrada, tabla(x=[1]))
        self.assertTrue(self.widget.Error.definitions_table.is_shown())
        self.send_signal(self.entrada, definiciones(("a", "x")))
        self.assertFalse(self.widget.Error.definitions_table.is_shown())

    def retardos(self, n=24, variables="xyzuv"):
        return [(v, "") for v in variables] + [
            (f"{v}_t-{k}", f"shift({v}, -{k})")
            for v in variables for k in range(1, n + 1)]

    def test_agrupar(self):
        w = self.widget
        self.aristas(*self.retardos(), ("dos", "shift(x, -2) * 2"),
                     ("usa", "`x_t-3` + 1"))
        self.assertEqual(len(w.graph.nodes), 127)
        # 5 originales, 5 grupos, «dos», «usa» y el retardo que usa «usa»
        self.assertEqual(len(w.shown.nodes), 13)
        grupo, = [n for n in w.shown.nodes if n.name == "23 retardos de x"]
        self.assertEqual([m.name for m in grupo.members][:3],
                         ["x_t-1", "x_t-2", "x_t-4"])
        # elegir un retardo señala su grupo
        w._select_name("x_t-5")
        self.assertIs(w.shown.nodes[w._selected_index()], grupo)
        self.assertIn("shift(x, -5)", w.details.toPlainText())
        w._on_double_clicked(w.shown.nodes.index(grupo))
        self.assertEqual(len(w.shown.nodes), 13 - 1 + 23)
        w.group_lags = False
        w._on_grouping()
        self.assertEqual(len(w.shown.nodes), 127)

    def test_resaltar(self):
        w = self.widget
        self.aristas(("x", ""), ("y", ""), ("a", "shift(x, -1)"), ("b", "a + y"),
                     ("c", "b * 2"), ("d", "y"))
        w._select_name("b")
        estados = {i.node.name: i.state for i in w.scene.nodes}
        g = owdependencygraph
        self.assertEqual(estados, {
            "x": g.SOURCE, "y": g.SOURCE, "a": g.SOURCE, "b": g.CHOSEN,
            "c": g.TARGET, "d": g.DIMMED})
        texto = w.details.toPlainText()
        self.assertIn("Depende de (2)", texto)
        self.assertIn("Alimenta a (1)", texto)
        w._on_clicked(None)
        self.assertEqual({i.state for i in w.scene.nodes}, {g.NORMAL})

    def cruces(self, escena):
        """Flechas que pasan por detrás de un nodo que no es suyo, y etiquetas
        que tapa algún nodo."""
        nodos = [(i.index, i.mapRectToScene(i.rect)) for i in escena.nodes]
        malas, tapadas = [], []
        for item in escena.edges:
            e = item.edge
            puntos = [item.mapToScene(item.path.pointAtPercent(i / 150))
                      for i in range(151)]
            for indice, caja in nodos:
                if indice not in (e.source, e.target) \
                        and any(caja.contains(p) for p in puntos):
                    malas.append((e.source, e.target, indice))
                if item.mapRectToScene(item.label_rect).intersects(caja):
                    tapadas.append((e.source, e.target, indice))
        return malas, tapadas

    def test_ninguna_flecha_por_detras_de_un_nodo(self):
        w = self.widget
        originales = [(v, "") for v in ("Ventas", "Precio", "PM2_5", "Temp")]
        nombres = [v for v, _ in originales]
        formas = ["mean({},-6,0)", "sd({0},-6,0)+{0}*max({0},-24,0)-shift({0},-9)",
                  "max({},-24,0)", "{0}/shift({0},-7)"]

        def derivadas(n):
            return [(f"d{i + 1}" + "x" * (i % 5 * 4), formas[i % 4].format(
                nombres[i // 4 % 4])) for i in range(n)]

        rng = np.random.RandomState(1)
        azar = list(originales)
        for i in range(60):
            usa = rng.choice(len(azar), min(len(azar), rng.randint(1, 4)), False)
            azar.append((f"a{i}", " + ".join(
                f"shift({azar[j][0]}, {rng.randint(-9, 9)})" for j in usa)))
        casos = {
            "13": originales + derivadas(13),
            "16 y dos más": originales + derivadas(16) + [
                ("r1", "d1 * 2"), ("r2", "shift(d2xxxx, -1)")],
            "40": originales + derivadas(40),
            "retardos": self.retardos(9, nombres),
            "al azar": azar,
            "ciclos": originales + derivadas(14) + [
                ("p", "q + Temp"), ("q", "s - Ventas"), ("s", "p * d1"),
                ("solo", "solo + 1")],
            "muchas originales": [(f"o{i}", "") for i in range(50)] + [
                (f"e{i}", f"o{i} * shift(o{(i * 7) % 50}, -1)")
                for i in range(50)]}
        for agrupar in (True, False):
            w.group_lags = agrupar
            for nombre, filas in casos.items():
                self.aristas(*filas)
                malas, tapadas = self.cruces(w.scene)
                self.assertEqual(malas, [], nombre)
                self.assertEqual(tapadas, [], nombre)
                self.assertEqual(self.cruces(w.export_scene)[0], [], nombre)
        # al desplegar un grupo
        w.group_lags = True
        self.aristas(*self.retardos(20, nombres), ("z", "Temp * Ventas"))
        for _ in range(2):
            w._on_double_clicked(next(
                i for i, n in enumerate(w.shown.nodes) if n.members))
            self.assertEqual(self.cruces(w.scene), ([], []))

    def test_nombres_largos_parecidos(self):
        largo = "ALJARAFE-Concentración de partículas en suspensión {} media diaria"
        self.aristas((largo.format("PM10"), ""), (largo.format("PM2.5"), ""),
                     (largo.format("de otra cosa bien distinta") + " fin", ""))
        nombres = [i.name for i in self.widget.scene.nodes]
        self.assertEqual(len(set(nombres)), 3)
        self.assertEqual(nombres[0], largo.format("PM10"))

    def test_raton(self):
        w = self.widget
        self.aristas(("x", ""), ("a", "shift(x, -1)"))
        w.show()
        w.resize(900, 500)
        self.process_events()
        vista = w.view
        punto = vista.mapFromScene(w.scene.nodes[1].pos())
        QTest.mouseClick(vista.viewport(), Qt.LeftButton, pos=punto)
        self.assertEqual(w.selected_name, "a")
        QTest.mouseClick(vista.viewport(), Qt.LeftButton, pos=QPoint(3, 3))
        self.assertEqual(w.selected_name, "")
        antes = vista.transform().m11()
        vista.zoom(1.3)
        self.assertGreater(vista.transform().m11(), antes)
        for _ in range(60):
            vista.zoom(0.5)
        self.assertGreater(vista.transform().m11(), 0.01)
        vista.fit()
        self.assertAlmostEqual(vista.transform().m11(), antes)
        w.hide()

    def test_muchas_variables(self):
        w = self.widget
        tabla_def = definiciones(*self.retardos(400))
        w.group_lags = False
        _, tiempo = comun.cronometro(
            lambda: self.send_signal(self.entrada, tabla_def))
        self.assertLess(tiempo, 5)
        cajas = [i.mapRectToScene(i.rect) for i in w.scene.nodes]
        self.assertEqual(len(cajas), 2005)
        for a in cajas[::40]:
            self.assertEqual(sum(a.intersects(b) for b in cajas), 1)
        _, tiempo = comun.cronometro(lambda: w._select_name("x"))
        self.assertLess(tiempo, 1)
        _, tiempo = comun.cronometro(w.grab)
        self.assertLess(tiempo, 2)

    def test_imagen_e_informe(self):
        w = self.widget
        w.send_report()
        self.aristas(*self.retardos(), ("c", "sd(x, -24, 0)"))
        w._select_name("c")
        for filas in (None, self.retardos(300)):
            if filas:
                w.group_lags = False
                self.aristas(*filas)
            imagen = io.BytesIO()
            with patch("orangewidget.utils.saveplot.save_plot") as guardar:
                w.save_graph()
                escena = guardar.call_args[0][0]
            self.assertEqual(len(escena.nodes), len(w.shown.nodes))
            with tempfile.TemporaryDirectory() as carpeta:
                ruta = os.path.join(carpeta, "grafo.png")
                PngFormat.write(ruta, escena)
                self.assertGreater(os.path.getsize(ruta), 5000)
            del imagen
        w.report_html = ""
        w.send_report()
        self.assertIn("<img", w.report_html)

    def test_guardar_y_reabrir(self):
        w = self.widget
        self.aristas(("x", ""), ("a", "x"))
        w._select_name("a")
        ajustes = w.settingsHandler.pack_data(w)
        literal_dumps(ajustes)
        otro = self.create_widget(OWDependencyGraph, stored_settings=ajustes)
        self.send_signal(self.entrada, definiciones(("x", ""), ("a", "x")),
                         widget=otro)
        self.assertEqual(otro._selected_index(), 1)
        for ajustes in ({"selected_name": 3}, {"group_lags": "x"},
                        {"show_labels": None, "group_lags": 2}):
            dañado = self.create_widget(OWDependencyGraph, stored_settings=ajustes)
            self.assertIs(dañado.group_lags, True)
            self.assertIs(dañado.show_labels, True)

    @unittest.skipUnless(CON_NETWORK, "sin Orange3-Network")
    def test_con_network(self):
        from orangecontrib.network.widgets.OWNxExplorer import OWNxExplorer
        salida = OWDependencyGraph.Outputs.network
        self.aristas(("b", ""), ("a", ""), ("d", "c + shift(a, -2)"),
                     ("c", "mean(a, -3, 0) * b"))
        red = self.get_output(salida)
        self.assertEqual(red.number_of_nodes(), 4)
        nombres = list(red.nodes.get_column("Variable"))
        matriz = red.edges[0].edges.tocoo()
        datos = red.edges[0].edge_data
        self.assertTrue(red.edges[0].directed)
        self.assertEqual(
            {(nombres[i], nombres[j]): t for i, j, t in
             zip(matriz.row, matriz.col, datos.get_column("Retardo"))},
            {("a", "d"): "t-2", ("c", "d"): "t", ("b", "c"): "t",
             ("a", "c"): "mean [t-3, t]"})
        explorador = self.create_widget(OWNxExplorer)
        self.send_signal(explorador.Inputs.network, red, widget=explorador)
        explorador.onDeleteWidget()
        self.aristas(("a", ""))
        self.assertEqual(self.get_output(salida).number_of_edges(), 0)
        self.send_signal(self.entrada, None)
        self.assertIsNone(self.get_output(salida))

    def test_sin_network(self):
        spec = importlib.util.spec_from_file_location(
            "grafo_sin_network", owdependencygraph.__file__)
        modulo = importlib.util.module_from_spec(spec)
        with patch.dict(sys.modules, {"orangecontrib.network": None}), \
                patch.dict(sys.modules, {"grafo_sin_network": modulo}):
            spec.loader.exec_module(modulo)
            self.assertIsNone(modulo.Network)
            self.assertFalse(hasattr(modulo.OWDependencyGraph.Outputs, "network"))
            w = self.create_widget(modulo.OWDependencyGraph)
            self.send_signal(modulo.OWDependencyGraph.Inputs.definitions,
                             definiciones(("a", "x")), widget=w)
            self.assertEqual(len(w.graph.edges), 1)


class TestFlujo(WidgetTest):
    def test_form_timeseries_a_prediccion(self):
        n = 80
        rng = np.random.RandomState(0)
        dominio = Domain(
            [TimeVariable("Fecha", have_date=1), ContinuousVariable("Temp.")],
            ContinuousVariable("Ventas"))
        t = np.arange(n)
        orden = rng.permutation(n)
        datos = Table.from_numpy(
            dominio, np.c_[t * 86400., 20 + np.sin(t / 5)][orden],
            (50 + t * 0.3 + np.sin(t / 3) * 4 + rng.randn(n))[orden])

        formar = self.create_widget(OWTableToTimeseries)
        self.send_signal(formar.Inputs.data, datos, widget=formar)
        serie = self.get_output(formar.Outputs.time_series, widget=formar)
        self.assertIsInstance(serie, Timeseries)

        constructor = self.create_widget(OWTimeFeatures)
        constructor.definitions = lista(
            media="mean(Ventas, -7, -1)", cambio="Temp_ - shift(Temp_, -1)")
        self.send_signal(constructor.Inputs.data, serie, widget=constructor)
        ampliada = self.get_output(constructor.Outputs.data, widget=constructor)
        self.assertIsInstance(ampliada, Timeseries)
        self.assertIs(ampliada.time_variable, ampliada.domain["Fecha"])
        self.assertEqual(ampliada.domain.class_var.name, "Ventas")
        ventas = serie.get_column("Ventas")
        self.assertAlmostEqual(ampliada.get_column("media")[20],
                               ventas[13:20].mean())

        grafo = self.create_widget(OWDependencyGraph)
        self.send_signal(
            grafo.Inputs.definitions,
            self.get_output(constructor.Outputs.definitions, widget=constructor),
            widget=grafo)
        self.assertEqual([x.name for x in grafo.graph.nodes],
                         ["Fecha", "Temp.", "Ventas", "media", "cambio"])
        self.assertEqual(sorted(e.label for e in grafo.graph.edges),
                         ["mean [t-7, t-1]", "t, t-1"])
        self.assertFalse(grafo.Warning.active)

        retardos = self.create_widget(OWLagVariables)
        self.send_signal(retardos.Inputs.time_series, ampliada, widget=retardos)
        self.assertEqual([v.name for v in retardos.candidates],
                         ["Temp.", "media", "cambio", "Ventas"])
        retardos.operations = [
            {"variables": ["media"], "window": 2, "direction": 0}]
        retardos._apply()
        self.assertIn("media_t-2", self.get_output(
            retardos.Outputs.time_series, widget=retardos).domain)

        prediccion = self.create_widget(OWRegressionModel)
        prediccion.exog_ar_order = 2
        self.send_signal(prediccion.Inputs.time_series, ampliada,
                         widget=prediccion)
        self.send_signal(prediccion.Inputs.learner, LinearRegressionLearner(),
                         widget=prediccion)
        pronostico = self.get_output(prediccion.Outputs.forecast,
                                     widget=prediccion)
        self.assertFalse(np.isnan(pronostico.X).any())
        modelo = self.get_output(prediccion.Outputs.learner, widget=prediccion)
        resultado = model_evaluation(ampliada, [modelo, ARIMA((1, 0, 0))], 3, 2)
        # cabecera y, por modelo, los errores de prueba y de ajuste
        self.assertEqual(len(resultado), 5)
        for fila in resultado[1:3]:
            self.assertTrue(np.isfinite(float(fila[1])), fila)

    def test_registro_y_flujo_del_original(self):
        from importlib.metadata import EntryPoint
        registro = WidgetRegistry()
        paquete = "orangecontrib.orange_gualbe_ts.widgets"
        WidgetDiscovery(registro).run([
            EntryPoint("Utilidades", paquete, "orange.widgets"),
            EntryPoint("Timeseries", "orangecontrib.timeseries.widgets",
                       "orange.widgets")])
        propios = sorted((w for w in registro.widgets()
                          if w.qualified_name.startswith(paquete)),
                         key=lambda w: w.priority)
        self.assertEqual([w.name for w in propios], [
            "Variables Lag/Lead", "Constructor de Variables Temporales",
            "Grafo de Dependencias de Variables", "Predicción vía Regresión"])
        retardos, constructor, grafo, prediccion = propios
        salida, defs = constructor.outputs
        for destino in (retardos, prediccion, constructor):
            self.assertTrue(compatible_channels(salida, destino.inputs[0]))
        self.assertTrue(compatible_channels(defs, grafo.inputs[0]))

        original = "timefeatures.widgets.owtimefeaturesconstructor." \
                   "owtimefeaturesconstructor"
        original_grafo = "timefeatures.widgets.owvardependencygraph." \
                         "owvardependencygraph"
        ows = f"""<?xml version='1.0' encoding='utf-8'?>
<scheme version="2.0" title="" description="">
 <nodes>
  <node id="0" name="Time Features Constructor" qualified_name="{original}"
        project_name="TimeFeatures" version="" title="TFC" position="(1, 1)"/>
  <node id="1" name="Variable Dependency Graph" qualified_name="{original_grafo}"
        project_name="TimeFeatures" version="" title="VDG" position="(2, 1)"/>
 </nodes>
 <links><link id="0" source_node_id="0" sink_node_id="1"
   source_channel="Variable Definitions" sink_channel="Variable Definitions"
   enabled="true"/></links>
 <annotations/>
 <node_properties>
  <properties node_id="0" format="pickle">{comun_pickle()}</properties>
 </node_properties>
</scheme>"""
        flujo, errores = Scheme(), []
        scheme_load(flujo, io.BytesIO(ows.encode()), registro, errores.append)
        self.assertEqual(errores, [])
        self.assertEqual([n.description.name for n in flujo.nodes],
                         [constructor.name, grafo.name])
        self.assertEqual(len(flujo.links), 1)


def comun_pickle():
    """Ajustes con una clase de un módulo que no está, como los del add-on
    original cuando no está instalado."""
    import base64
    return base64.encodebytes(
        b"ctimefeatures.widgets.owtimefeaturesconstructor\n"
        b"ContinuousDescriptor\n.").decode()


if __name__ == "__main__":
    unittest.main()
