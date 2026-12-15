# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Gualberto Asencio Cortés
# Part of orange_gualbe_ts. See the LICENSE and NOTICE files for details.

"""Variables Lag/Lead, sin pantalla."""
import unittest

import comun  # noqa: F401  (antes que Orange)

import numpy as np
import pandas as pd

from Orange.data import ContinuousVariable, DiscreteVariable, Domain, \
    StringVariable, Table, TimeVariable
from Orange.widgets.tests.base import WidgetTest
from orangecontrib.timeseries import Timeseries

from orangecontrib.orange_gualbe_ts.widgets.owlagvariables import (
    FUTURE, PAST, OWLagVariables, shift_column)

NAN = np.nan
DIA = 86400.


def serie(n=12, semilla=0, huecos=True, desordenar=False):
    """Serie diaria con dos atributos, una categórica, objetivo y metas."""
    r = np.random.RandomState(semilla)
    tiempo = TimeVariable("Fecha", have_date=1)
    dominio = Domain(
        [tiempo, ContinuousVariable("x"), ContinuousVariable("y"),
         DiscreteVariable("turno", values=("mañana", "tarde"))],
        ContinuousVariable("ventas"),
        [StringVariable("nota"), ContinuousVariable("peso")])
    X = np.column_stack([np.arange(n) * DIA, r.randn(n).round(3),
                         r.randn(n).round(3), r.randint(0, 2, n)])
    Y = r.randn(n).round(3)
    if huecos:
        X[0, 1] = X[n - 1, 1] = X[n // 2, 2] = NAN
        Y[1] = NAN
    metas = np.array([[f"fila {i}", float(i)] for i in range(n)], dtype=object)
    datos = Timeseries.from_numpy(dominio, X, Y, metas, time_attr=tiempo)
    if desordenar:
        # una serie con su variable temporal, pero desordenada, como sale de
        # Data Sampler: Timeseries conserva la variable al elegir filas
        datos = datos[r.permutation(n)]
    return datos


def operacion(variables, ventana, direccion):
    return {"variables": list(variables), "window": ventana,
            "direction": direccion}


class TestCalculo(unittest.TestCase):
    """Los desplazamientos, frente a pandas."""

    def test_desplazar_columna(self):
        columna = np.array([1., NAN, 3., 4., 5.])
        for k in range(0, 7):
            for direccion, signo in ((PAST, 1), (FUTURE, -1)):
                esperado = pd.Series(columna).shift(signo * k).to_numpy()
                np.testing.assert_array_equal(
                    shift_column(columna, k, direccion), esperado,
                    f"k={k}, {direccion}")

    def test_cada_retardo_y_adelanto(self):
        datos = serie(15)
        ops = [operacion(["x", "turno", "ventas"], 4, PAST),
               operacion(["x", "y"], 3, FUTURE)]
        salida, nuevas = OWLagVariables._compute(datos, ops)
        self.assertEqual(nuevas, 3 * 4 + 2 * 3)
        for nombre in ("x", "turno", "ventas", "y"):
            original = pd.Series(datos.get_column(nombre))
            for k in range(1, 5):
                for signo, sufijo in ((1, "-"), (-1, "+")):
                    columna = f"{nombre}_t{sufijo}{k}"
                    if columna not in salida.domain:
                        continue
                    np.testing.assert_array_equal(
                        salida.get_column(columna),
                        original.shift(signo * k).to_numpy(), columna)

    def test_ventana_mayor_que_la_serie(self):
        datos = serie(5)
        salida, _ = OWLagVariables._compute(
            datos, [operacion(["x"], 8, PAST), operacion(["x"], 8, FUTURE)])
        for k in (5, 6, 8):
            self.assertTrue(np.isnan(salida.get_column(f"x_t-{k}")).all())
            self.assertTrue(np.isnan(salida.get_column(f"x_t+{k}")).all())

    def test_operaciones_repetidas_se_juntan(self):
        datos = serie()
        salida, nuevas = OWLagVariables._compute(
            datos, [operacion(["x"], 2, PAST), operacion(["x"], 4, PAST),
                    operacion(["x"], 1, PAST)])
        self.assertEqual(nuevas, 4)
        self.assertEqual(
            [v.name for v in salida.domain.attributes],
            ["Fecha", "y", "turno", "ventas",
             "x_t-4", "x_t-3", "x_t-2", "x_t-1", "x"])

    def test_nombres_unicos(self):
        datos = serie()
        dominio = datos.domain
        con_nombres = Timeseries.from_numpy(
            Domain(dominio.attributes + (ContinuousVariable("x_t-1"),),
                   dominio.class_vars,
                   dominio.metas + (ContinuousVariable("x_t+1"),)),
            np.column_stack([datos.X, np.zeros(len(datos))]), datos.Y,
            np.column_stack([datos.metas, np.zeros(len(datos))]),
            time_attr=dominio["Fecha"])
        salida, _ = OWLagVariables._compute(
            con_nombres, [operacion(["x"], 2, PAST), operacion(["x"], 1, FUTURE)])
        nombres = [v.name for v in salida.domain.variables + salida.domain.metas]
        self.assertEqual(len(nombres), len(set(nombres)))
        np.testing.assert_array_equal(
            salida.get_column("x_t-1"), np.zeros(len(datos)),
            "la columna que ya se llamaba x_t-1 no cambia")
        nueva = [n for n in nombres if n.startswith("x_t-1 ")]
        self.assertEqual(len(nueva), 1)
        np.testing.assert_array_equal(
            salida.get_column(nueva[0]),
            pd.Series(datos.get_column("x")).shift(1).to_numpy())

    def test_conserva_el_resto(self):
        datos = serie()
        salida, _ = OWLagVariables._compute(
            datos, [operacion(["x", "ventas"], 2, PAST)])
        self.assertIsInstance(salida, Timeseries)
        self.assertIs(salida.time_variable, datos.domain["Fecha"])
        np.testing.assert_array_equal(salida.ids, datos.ids)
        self.assertEqual(salida.domain.metas, datos.domain.metas)
        np.testing.assert_array_equal(salida.metas, datos.metas)
        for variable in datos.domain.variables:
            np.testing.assert_array_equal(
                salida.get_column(variable.name), datos.get_column(variable),
                variable.name)
        # documentado en CLAUDE.md: la salida no lleva objetivo; la variable
        # objetivo sigue, como un atributo más
        self.assertEqual(salida.domain.class_vars, ())
        self.assertIn(datos.domain.class_var, salida.domain.attributes)

    def test_lista_vacia(self):
        datos = serie()
        salida, nuevas = OWLagVariables._compute(datos, [])
        self.assertEqual(nuevas, 0)
        np.testing.assert_array_equal(salida.metas, datos.metas)


class TestWidget(WidgetTest):
    def setUp(self):
        self.widget = self.create_widget(OWLagVariables)
        self.entrada = OWLagVariables.Inputs.time_series
        self.salida = OWLagVariables.Outputs.time_series

    def elige(self, nombres, ventana, direccion, widget=None):
        """Añade una operación como el usuario: eligiendo en la lista."""
        w = widget or self.widget
        seleccion = w.var_view.selectionModel()
        seleccion.clear()
        for i, variable in enumerate(w.var_model):
            if variable.name in nombres:
                seleccion.select(w.var_model.index(i),
                                 seleccion.SelectionFlag.Select)
        w.controls.window_size.setValue(ventana)
        w.controls.direction.buttons[direccion].click()
        w.add_op_button.click()

    def test_interfaz_y_aplicar(self):
        w = self.widget
        datos = serie()
        self.send_signal(self.entrada, datos)
        self.assertIsNone(self.get_output(self.salida))
        self.assertEqual([v.name for v in w.var_model],
                         ["x", "y", "turno", "ventas"])
        self.elige(["x", "turno"], 2, PAST)
        self.elige(["y"], 1, FUTURE)
        self.assertTrue(w.Warning.stale_output.is_shown())
        self.assertEqual(w.operations, [operacion(["x", "turno"], 2, PAST),
                                        operacion(["y"], 1, FUTURE)])
        w._apply()
        self.assertFalse(w.Warning.stale_output.is_shown())
        esperado, _ = OWLagVariables._compute(datos, w.operations)
        salida = self.get_output(self.salida)
        np.testing.assert_array_equal(salida.X, esperado.X)
        self.assertEqual(salida.domain, esperado.domain)

    def test_aviso_de_salida_vieja(self):
        w = self.widget
        datos = serie()
        self.send_signal(self.entrada, datos)
        self.elige(["x"], 1, PAST)
        w._apply()
        self.assertFalse(w.Warning.stale_output.is_shown())
        self.send_signal(self.entrada, serie(semilla=3))
        self.assertTrue(w.Warning.stale_output.is_shown())
        self.assertIsNone(self.get_output(self.salida))
        w._apply()
        self.assertFalse(w.Warning.stale_output.is_shown())
        w.ops_widget.setCurrentRow(0)
        w.remove_op_button.click()
        self.assertTrue(w.Warning.stale_output.is_shown())
        w._apply()
        # sin operaciones, las mismas columnas (el objetivo, como atributo)
        self.assertEqual(self.get_output(self.salida).X.shape[1],
                         len(datos.domain.variables))

    def test_sin_variable_temporal(self):
        w = self.widget
        tabla = Table.from_numpy(Domain([ContinuousVariable("x")]),
                                 np.arange(5.)[:, None])
        self.send_signal(self.entrada, Timeseries.from_data_table(tabla))
        self.assertTrue(w.Error.no_time_variable.is_shown())
        self.assertIsNone(self.get_output(self.salida))
        self.send_signal(self.entrada, serie())
        self.assertFalse(w.Error.no_time_variable.is_shown())

    def test_guardar_y_reabrir_con_los_datos_despues(self):
        w = self.widget
        datos = serie()
        self.send_signal(self.entrada, datos)
        self.elige(["x", "ventas"], 3, PAST)
        self.elige(["y"], 2, FUTURE)
        w._apply()
        antes = self.get_output(self.salida)
        ajustes = w.settingsHandler.pack_data(w)

        otro = self.create_widget(OWLagVariables, stored_settings=ajustes)
        self.assertEqual(otro.operations, w.operations)
        self.assertEqual((otro.window_size, otro.direction), (2, FUTURE))
        self.assertTrue(otro.controls.direction.buttons[FUTURE].isChecked())
        self.assertEqual(otro.ops_widget.count(), 2)
        self.send_signal(self.entrada, datos, widget=otro)
        self.assertEqual(otro.operations, w.operations)
        # al abrir un flujo no calcula hasta pulsar «Aplicar»: lo avisa
        self.assertTrue(otro.Warning.stale_output.is_shown())
        otro._apply()
        despues = self.get_output(self.salida, widget=otro)
        self.assertEqual(despues.domain, antes.domain)
        np.testing.assert_array_equal(despues.X, antes.X)

    def test_ajustes_de_otra_tabla(self):
        """Operaciones guardadas con variables que la tabla ya no tiene."""
        otro = self.create_widget(OWLagVariables, stored_settings={
            "operations": [operacion(["x"], 2, PAST),
                           operacion(["ya no está"], 3, PAST)],
            "window_size": 2, "direction": PAST})
        datos = serie()
        self.send_signal(self.entrada, datos, widget=otro)
        otro._apply()
        salida = self.get_output(self.salida, widget=otro)
        self.assertIn("x_t-2", salida.domain)
        self.assertEqual(otro.operations[1]["variables"], ["ya no está"])

    def test_avisa_si_falta_una_variable_de_las_operaciones(self):
        w = self.widget
        self.send_signal(self.entrada, serie())
        self.elige(["x", "y"], 2, PAST)
        w._apply()
        self.assertFalse(w.Warning.missing_variables.is_shown())
        dominio = serie().domain
        sin_y = serie().transform(Domain(
            [v for v in dominio.attributes if v.name != "y"],
            dominio.class_vars, dominio.metas))
        sin_y = Timeseries.from_data_table(sin_y, dominio["Fecha"])
        self.send_signal(self.entrada, sin_y)
        w._apply()
        self.assertIn("«y»", str(w.Warning.missing_variables))
        self.assertNotIn("«x»", str(w.Warning.missing_variables))
        self.assertIn("x_t-2", self.get_output(self.salida).domain)
        self.send_signal(self.entrada, serie())
        w._apply()
        self.assertFalse(w.Warning.missing_variables.is_shown())

    def test_serie_desordenada(self):
        """Desplaza en el orden del tiempo y devuelve las filas como llegan."""
        w = self.widget
        ordenada = serie(huecos=False)
        desordenada = serie(huecos=False, desordenar=True)
        self.send_signal(self.entrada, desordenada)
        self.elige(["x", "turno"], 2, PAST)
        self.elige(["x"], 1, FUTURE)
        w._apply()
        salida = self.get_output(self.salida)
        self.assertFalse(w.Warning.active)
        np.testing.assert_array_equal(salida.get_column("Fecha"),
                                      desordenada.get_column("Fecha"))
        bien, _ = OWLagVariables._compute(ordenada, w.operations)
        por_fecha = np.argsort(salida.get_column("Fecha"))
        for variable in bien.domain.attributes:
            np.testing.assert_array_equal(
                salida.get_column(variable.name)[por_fecha],
                bien.get_column(variable.name), variable.name)

    def test_tras_data_sampler(self):
        """Form Timeseries → Data Sampler → Variables Lag/Lead, con los widgets
        de Orange: t-1 es la fila anterior que queda, no el instante anterior."""
        from Orange.widgets.data.owdatasampler import OWDataSampler
        from orangecontrib.timeseries.widgets.owtabletotimeseries import \
            OWTableToTimeseries
        datos = serie(40, huecos=False)
        tabla = Table.from_table(datos.domain, datos)
        formar = self.create_widget(OWTableToTimeseries)
        self.send_signal(formar.Inputs.data, tabla, widget=formar)
        forma = self.get_output(formar.Outputs.time_series, widget=formar)
        muestra = self.create_widget(OWDataSampler, stored_settings={
            "sampling_type": 0, "sampleSizePercentage": 70,
            "use_seed": True, "replacement": False, "stratify": False})
        self.send_signal(muestra.Inputs.data, forma, widget=muestra)
        elegidas = self.get_output(muestra.Outputs.data_sample, widget=muestra)
        tiempo = elegidas.get_column("Fecha")
        self.assertIsInstance(elegidas, Timeseries)
        self.assertFalse(np.all(np.diff(tiempo) > 0), "Data Sampler desordena")

        w = self.widget
        self.send_signal(self.entrada, elegidas)
        self.elige(["x"], 1, PAST)
        w._apply()
        salida = self.get_output(self.salida)
        orden = np.argsort(tiempo)
        x = elegidas.get_column("x")[orden]
        np.testing.assert_array_equal(salida.get_column("x_t-1")[orden],
                                      pd.Series(x).shift(1).to_numpy())
        # su variable temporal es igual a la del dominio, pero no el mismo
        # objeto: no es candidata y la salida apunta a la del dominio
        self.assertNotIn("Fecha", [v.name for v in w.var_model])
        self.assertIs(salida.time_variable, salida.domain["Fecha"])
        al_cien = self.create_widget(OWDataSampler, stored_settings={
            "sampling_type": 0, "sampleSizePercentage": 100,
            "use_seed": True, "replacement": False, "stratify": False})
        self.send_signal(al_cien.Inputs.data, forma, widget=al_cien)
        barajada = self.get_output(al_cien.Outputs.data_sample, widget=al_cien)
        self.send_signal(self.entrada, barajada)
        w._apply()
        salida = self.get_output(self.salida)
        bien, _ = OWLagVariables._compute(forma, w.operations)
        self.assertEqual(salida.domain, bien.domain)
        por_fecha = np.argsort(salida.get_column("Fecha"))
        np.testing.assert_array_equal(salida.X[por_fecha], bien.X)

    def test_instantes_repetidos(self):
        """Dos series apiladas: no hay un orden correcto y lo avisa."""
        w = self.widget
        una, otra = serie(huecos=False), serie(semilla=5, huecos=False)
        apiladas = Timeseries.from_numpy(
            una.domain, np.vstack([una.X, otra.X]), np.hstack([una.Y, otra.Y]),
            np.vstack([una.metas, otra.metas]), time_attr=una.domain["Fecha"])
        self.send_signal(self.entrada, apiladas)
        self.elige(["x"], 1, PAST)
        w._apply()
        self.assertTrue(w.Warning.repeated_times.is_shown())
        self.send_signal(self.entrada, una)
        w._apply()
        self.assertFalse(w.Warning.repeated_times.is_shown())


if __name__ == "__main__":
    unittest.main()
