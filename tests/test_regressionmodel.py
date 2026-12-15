# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Gualberto Asencio Cortés
# Part of orange_gualbe_ts. See the LICENSE and NOTICE files for details.

"""Predicción vía Regresión (widget y RegressionForecaster), sin pantalla."""
import unittest

import comun  # noqa: F401  (antes que Orange)

import numpy as np

from Orange.base import Learner, Model
from Orange.data import ContinuousVariable, Domain, Table, TimeVariable
from Orange.regression import LinearRegressionLearner
from Orange.widgets.tests.base import WidgetTest
from orangecontrib.timeseries import ARIMA, VAR, Timeseries, model_evaluation

from orangecontrib.orange_gualbe_ts.models import RegressionForecaster, \
    fill_forward
from orangecontrib.orange_gualbe_ts.widgets.owregressionmodel import \
    OWRegressionModel, in_time_order

NAN = np.nan
DIA = 86400.


def serie(n=40, semilla=0, exogenas=("temp", "lluvia"), y=None):
    r = np.random.RandomState(semilla)
    tiempo = TimeVariable("Fecha", have_date=1)
    t = np.arange(n)
    X = np.column_stack([t * DIA] + [
        np.sin(t / (3 + i)) * 4 + r.randn(n) * .3 for i in range(len(exogenas))])
    if y is None:
        y = 20 + np.cumsum(r.randn(n)) + np.sin(t / 4) * 3
    dominio = Domain([tiempo] + [ContinuousVariable(e) for e in exogenas],
                     ContinuousVariable("ventas"))
    return Timeseries.from_numpy(dominio, X, np.asarray(y, dtype=float),
                                 time_attr=tiempo)


class ModeloFijo(Model):
    """Predice con pesos fijos, sin aprender nada de los datos: así el valor
    ajustado de cada fila solo depende de los atributos de esa fila."""

    def predict(self, X):
        return X @ (1. / np.arange(1, X.shape[1] + 1))


class AprendizFijo(Learner):
    name = "fijo"
    preprocessors = ()

    def fit_storage(self, data):
        return ModeloFijo(data.domain)


def a_mano(y, exog, p, q, learner):
    """Tabla de retardos, modelo, valores ajustados y pronóstico recursivo,
    hechos aquí, sin RegressionForecaster."""
    n = len(y)
    start = max(p, q) if q and exog.shape[1] else p
    filas = range(start, n)
    columnas = [[y[t - k] for t in filas] for k in range(1, p + 1)]
    if q and exog.shape[1]:
        columnas += [[exog[t - k, j] for t in filas]
                     for j in range(exog.shape[1]) for k in range(1, q + 1)]
    nombres = [f"a{i}" for i in range(len(columnas))]
    tabla = Table.from_numpy(
        Domain([ContinuousVariable(c) for c in nombres],
               ContinuousVariable("objetivo")),
        np.array(columnas).T, y[start:])
    modelo = learner(tabla)
    ajustados = np.asarray(modelo(tabla), dtype=float)

    historia, exogenas, pronostico = list(y), exog.copy(), []
    for _ in range(3):
        fila = [historia[-k] for k in range(1, p + 1)]
        if q and exog.shape[1]:
            fila += [exogenas[-k, j] for j in range(exog.shape[1])
                     for k in range(1, q + 1)]
        valor = float(np.asarray(modelo(Table.from_numpy(
            tabla.domain, np.array([fila]), [NAN]))).ravel()[0])
        pronostico.append(valor)
        historia.append(valor)
        exogenas = np.vstack([exogenas, exogenas[-1]])     # «carry forward»
    return ajustados, np.array(pronostico), start


class TestModelo(unittest.TestCase):
    def ajusta(self, datos, p, q, learner):
        """Como lo ajusta el widget."""
        modelo = RegressionForecaster(learner, p, q)
        modelo.fit(in_time_order(datos))
        return modelo

    def test_frente_a_un_calculo_a_mano(self):
        datos = serie()
        y = datos.get_column("ventas")
        exog = datos.X[:, 1:]
        for p, q in ((1, 0), (3, 0), (2, 1), (2, 4), (5, 2)):
            for learner in (LinearRegressionLearner(), AprendizFijo()):
                modelo = self.ajusta(datos, p, q, learner)
                ajustados, pronostico, start = a_mano(y, exog, p, q, learner)
                np.testing.assert_allclose(
                    modelo.fittedvalues(), ajustados, rtol=1e-9, atol=1e-9,
                    err_msg=f"ajustados p={p} q={q} {learner.name}")
                media, bajo, alto = modelo.predict(3, alpha=.05)
                np.testing.assert_allclose(
                    media, pronostico, rtol=1e-9, atol=1e-9,
                    err_msg=f"pronóstico p={p} q={q} {learner.name}")
                self.assertTrue(np.all(bajo <= media) and np.all(media <= alto))
                np.testing.assert_allclose(
                    modelo.residuals(as_table=False), y[start:] - ajustados,
                    rtol=1e-9, atol=1e-9)
                self.assertEqual(modelo.max_order, max(p, q))

    def test_sin_fuga_de_informacion(self):
        """El valor ajustado de la fila t no puede depender de y(t) ni de nada
        posterior, ni de las exógenas en t."""
        base = serie(30)
        for p, q in ((3, 0), (2, 3)):
            original = self.ajusta(base, p, q, AprendizFijo()).fittedvalues()
            start = max(p, q) if q else p
            for t in (start, start + 5, 29):
                cambiada = base.copy()
                with cambiada.unlocked():
                    cambiada.Y[t:] += 1000
                    cambiada.X[t:, 1:] -= 1000
                ajustados = self.ajusta(
                    cambiada, p, q, AprendizFijo()).fittedvalues()
                fila = t - start
                np.testing.assert_allclose(
                    ajustados[:fila + 1], original[:fila + 1], rtol=1e-12,
                    err_msg=f"p={p} q={q}: cambiar desde t={t} altera t o antes")
                if fila + 1 < len(original):
                    self.assertFalse(np.allclose(ajustados[fila + 1:],
                                                 original[fila + 1:]))

    def test_rellenar_hacia_delante(self):
        np.testing.assert_array_equal(
            fill_forward([NAN, 1, NAN, NAN, 4, NAN]), [NAN, 1, 1, 1, 4, 4])
        np.testing.assert_array_equal(
            fill_forward(np.array([[NAN, 2], [3, NAN]])), [[NAN, 2], [3, 2]])

    def test_sin_fuga_con_huecos_en_la_serie(self):
        """Con huecos, el valor ajustado de t sigue sin depender de y(t) ni de
        lo posterior: los huecos se rellenan solo hacia delante."""
        base = serie(30)
        with base.unlocked():
            base.Y[[10, 17, 18]] = NAN
            base.X[[5, 12], 1] = NAN
        for p, q in ((1, 0), (3, 0), (2, 2)):
            original = self.ajusta(base, p, q, AprendizFijo()).fittedvalues()
            start = max(p, q) if q else p
            for t in (11, 12, 19, 25):
                cambiada = base.copy()
                with cambiada.unlocked():
                    cambiada.Y[t:] += 1000
                    cambiada.X[t:, 1:] -= 1000
                ajustados = self.ajusta(
                    cambiada, p, q, AprendizFijo()).fittedvalues()
                np.testing.assert_allclose(
                    ajustados[:t - start + 1], original[:t - start + 1],
                    rtol=1e-12, err_msg=f"p={p} q={q} t={t}")
        # sin objetivo no hay valor que ajustar ni residuo, pero sí valor
        # ajustado, con el último valor anterior como retardo
        modelo = self.ajusta(base, 1, 0, AprendizFijo())
        y = base.get_column("ventas")
        self.assertTrue(np.isnan(modelo.residuals(as_table=False)[9]))
        np.testing.assert_allclose(modelo.fittedvalues()[10], y[9])
        np.testing.assert_allclose(modelo.fittedvalues()[17], y[16])

    def test_sin_fuga_en_model_evaluation(self):
        """`model_evaluation` interpola toda la serie: el pronóstico de cada
        tramo no puede usar valores del propio tramo."""
        n, pasos = 40, 2
        pronosticos = {}

        class Anotado(RegressionForecaster):
            def predict(self, *args, **kwargs):
                media = super().predict(*args, **kwargs)
                pronosticos.setdefault(clave, []).append(media[0].copy())
                return media

        for clave, extra in (("base", 0), ("cambiada", 1000)):
            datos = serie(n)
            with datos.unlocked():
                # hueco justo antes del último tramo: la interpolación lo
                # rellenaría con su primer valor
                datos.Y[n - pasos - 1] = NAN
                datos.Y[n - pasos:] += extra
            resultado = model_evaluation(
                datos, [Anotado(AprendizFijo(), 2, 0)], 3, pasos)
        primero = [p[0] for p in pronosticos.values()]
        np.testing.assert_allclose(primero[0], primero[1], rtol=1e-12)
        # con huecos, Model Evaluation no puede puntuar sus valores ajustados
        self.assertEqual(resultado[2][1:], ["err"] * 7)
        self.assertNotEqual(resultado[1][1], "err")

    def test_ordenes_mayores_que_la_serie(self):
        datos = serie(6)
        for p, q in ((6, 0), (9, 0), (2, 6), (2, 9)):
            with self.assertRaisesRegex(ValueError, "hacen falta más"):
                self.ajusta(datos, p, q, LinearRegressionLearner())
        self.ajusta(datos, 5, 0, LinearRegressionLearner())

    def test_model_evaluation_con_arima_y_var(self):
        datos = serie(60)
        modelos = [RegressionForecaster(LinearRegressionLearner(), 3, 1),
                   RegressionForecaster(AprendizFijo(), 2, 0),
                   ARIMA((1, 0, 0)), VAR(1)]
        resultado = model_evaluation(datos, modelos, 3, 2)
        cabecera, filas = resultado[0], resultado[1:]
        self.assertEqual(len(filas), 2 * len(modelos))
        rmse = cabecera.index("RMSE")
        for fila in filas:
            self.assertTrue(np.isfinite(float(fila[rmse])), fila)
        # con huecos en el objetivo, sin errores para los demás modelos (VAR,
        # de Orange3-Timeseries, se detiene con un IndexError por su cuenta)
        with datos.unlocked():
            datos.Y[[20, 21, 45]] = NAN
        resultado = model_evaluation(datos, modelos[:3], 3, 2)
        # la fila «in-sample» de este modelo sale «err» (Orange le quita el
        # nombre); las demás, con números
        filas = resultado[1:]
        self.assertEqual([f[0] for f in filas][1::2],
                         ["err (in-sample)"] * 2 + ["ARMA(1,0,0) (in-sample)"])
        for fila in filas[0::2] + filas[-1:]:
            self.assertTrue(np.isfinite(float(fila[rmse])), fila)


class TestWidget(WidgetTest):
    def setUp(self):
        self.widget = self.create_widget(OWRegressionModel)
        self.entradas, self.salidas = OWRegressionModel.Inputs, \
            OWRegressionModel.Outputs

    def salida(self, nombre="forecast", widget=None):
        return self.get_output(getattr(self.salidas, nombre), widget=widget)

    def prepara(self, ar=3, exog=1, pasos=4, widget=None):
        w = widget or self.widget
        w.controls.ar_order.setValue(ar)
        w.controls.exog_ar_order.setValue(exog)
        w.controls.forecast_steps.setValue(pasos)
        w.apply.now()

    def test_salidas_frente_al_modelo(self):
        datos = serie()
        self.prepara()
        self.send_signal(self.entradas.time_series, datos)
        self.send_signal(self.entradas.learner, LinearRegressionLearner())
        modelo = RegressionForecaster(LinearRegressionLearner(), 3, 1)
        modelo.fit(datos.interp())
        pronostico = self.salida()
        self.assertEqual(len(pronostico), 4)
        np.testing.assert_allclose(pronostico.X[:, 0],
                                   modelo.predict(4)[0], rtol=1e-9)
        ajustados = self.salida("fitted_values")
        np.testing.assert_allclose(ajustados.X[:, -1], modelo.fittedvalues(),
                                   rtol=1e-9)
        np.testing.assert_array_equal(
            ajustados.get_column("Fecha"), datos.get_column("Fecha")[3:])
        residuos = self.salida("residuals")
        np.testing.assert_allclose(
            residuos.X[:, -1], datos.Y[3:] - modelo.fittedvalues(), rtol=1e-9)
        # con huecos, los mismos valores que el modelo, sin interpolar
        con_huecos = datos.copy()
        with con_huecos.unlocked():
            con_huecos.Y[[8, 20]] = NAN
        self.send_signal(self.entradas.time_series, con_huecos)
        modelo = RegressionForecaster(LinearRegressionLearner(), 3, 1)
        modelo.fit(con_huecos)
        np.testing.assert_allclose(self.salida("fitted_values").X[:, -1],
                                   modelo.fittedvalues(), rtol=1e-9)
        self.assertTrue(np.isnan(self.salida("residuals").X[8 - 3, -1]))
        self.send_signal(self.entradas.time_series, datos)
        sin_ajustar = self.salida("learner")
        self.assertIsInstance(sin_ajustar, RegressionForecaster)
        self.assertEqual((sin_ajustar.ar_order, sin_ajustar.exog_ar_order),
                         (3, 1))

    def test_learner_sin_conectar_y_reconectado(self):
        w = self.widget
        datos = serie()
        self.send_signal(self.entradas.time_series, datos)
        self.assertTrue(w.Error.no_learner.is_shown())
        self.assertIsNone(self.salida())
        self.assertIsNone(self.salida("learner"))
        self.send_signal(self.entradas.learner, LinearRegressionLearner())
        self.assertFalse(w.Error.no_learner.is_shown())
        primero = self.salida().X.copy()
        self.send_signal(self.entradas.learner, None)
        self.assertTrue(w.Error.no_learner.is_shown())
        self.assertIsNone(self.salida())
        self.assertIsNone(self.salida("fitted_values"))
        self.assertIsNone(self.salida("learner"))
        self.send_signal(self.entradas.learner, LinearRegressionLearner())
        np.testing.assert_array_equal(self.salida().X, primero)
        self.send_signal(self.entradas.learner, AprendizFijo())
        self.assertFalse(np.allclose(self.salida().X, primero))
        self.assertIn("fijo", w.learner_label.text())

    def test_aviso_sin_exogenas(self):
        w = self.widget
        self.send_signal(self.entradas.learner, LinearRegressionLearner())
        self.prepara(exog=2)
        self.send_signal(self.entradas.time_series, serie(exogenas=()))
        self.assertTrue(w.Warning.no_exog_variables.is_shown())
        self.assertIsNotNone(self.salida())
        self.prepara(exog=0)
        self.assertFalse(w.Warning.no_exog_variables.is_shown())
        self.prepara(exog=2)
        self.send_signal(self.entradas.time_series, serie())
        self.assertFalse(w.Warning.no_exog_variables.is_shown())

    def test_ordenes_mayores_que_la_serie(self):
        w = self.widget
        self.send_signal(self.entradas.learner, LinearRegressionLearner())
        self.send_signal(self.entradas.time_series, serie(6))
        for ar, exog in ((8, 0), (2, 8)):
            self.prepara(ar=ar, exog=exog)
            self.assertTrue(w.Error.model_error.is_shown(), (ar, exog))
            self.assertIn("hacen falta más", str(w.Error.model_error))
            self.assertIsNone(self.salida())
        self.prepara(ar=2, exog=1)
        self.assertFalse(w.Error.model_error.is_shown())
        self.assertIsNotNone(self.salida())

    def test_sin_objetivo(self):
        w = self.widget
        datos = serie()
        sin = Timeseries.from_data_table(
            datos.transform(Domain(datos.domain.attributes)),
            datos.domain["Fecha"])
        self.send_signal(self.entradas.learner, LinearRegressionLearner())
        self.send_signal(self.entradas.time_series, sin)
        self.assertTrue(w.Error.no_target.is_shown())
        self.assertIsNone(self.salida())

    def test_guardar_y_reabrir(self):
        w = self.widget
        datos = serie()
        self.send_signal(self.entradas.time_series, datos)
        self.send_signal(self.entradas.learner, LinearRegressionLearner())
        self.prepara(ar=4, exog=2, pasos=6)
        w.controls.forecast_confint.setValue(80)
        w.controls.learner_name.setText("mi modelo")
        w.apply.now()
        antes = self.salida()
        ajustes = w.settingsHandler.pack_data(w)
        for orden in ((self.entradas.time_series, self.entradas.learner),
                      (self.entradas.learner, self.entradas.time_series)):
            otro = self.create_widget(OWRegressionModel, stored_settings=ajustes)
            self.assertEqual(
                (otro.ar_order, otro.exog_ar_order, otro.forecast_steps,
                 otro.forecast_confint, otro.learner_name),
                (4, 2, 6, 80, "mi modelo"))
            for entrada in orden:
                valor = datos if entrada is self.entradas.time_series \
                    else LinearRegressionLearner()
                self.send_signal(entrada, valor, widget=otro)
            despues = self.salida(widget=otro)
            self.assertEqual(despues.domain, antes.domain)
            np.testing.assert_allclose(despues.X, antes.X, rtol=1e-12)
            self.assertEqual(self.salida("learner", widget=otro).name,
                             "mi modelo")

    def test_serie_desordenada(self):
        """Una serie con su variable temporal pero desordenada (Form Timeseries
        → Data Sampler) da el mismo modelo: `interp()` la ordena antes."""
        w = self.widget
        datos = serie()
        self.send_signal(self.entradas.learner, LinearRegressionLearner())
        self.send_signal(self.entradas.time_series, datos)
        ordenada = self.salida().X.copy()
        barajada = datos[np.random.RandomState(1).permutation(len(datos))]
        self.send_signal(self.entradas.time_series, barajada)
        self.assertFalse(w.Warning.active or w.Error.active)
        np.testing.assert_allclose(self.salida().X, ordenada, rtol=1e-9)


    def test_tras_data_sampler(self):
        """Form Timeseries → Data Sampler (100 %: solo cambia el orden). Su
        variable temporal es igual a la del dominio, pero no el mismo objeto:
        no puede entrar como exógena."""
        from Orange.widgets.data.owdatasampler import OWDataSampler
        datos = serie()
        muestra = self.create_widget(OWDataSampler, stored_settings={
            "sampling_type": 0, "sampleSizePercentage": 100,
            "use_seed": True, "replacement": False, "stratify": False})
        self.send_signal(muestra.Inputs.data, datos, widget=muestra)
        barajada = self.get_output(muestra.Outputs.data_sample, widget=muestra)
        self.assertFalse(np.all(np.diff(barajada.get_column("Fecha")) > 0))

        w = self.widget
        self.prepara(ar=2, exog=1)
        self.send_signal(self.entradas.learner, LinearRegressionLearner())
        salidas, columnas = [], []
        for entrada in (datos, barajada):
            self.send_signal(self.entradas.time_series, entrada)
            self.assertFalse(w.Warning.active or w.Error.active)
            salidas.append(self.salida().X.copy())
            modelo = RegressionForecaster(LinearRegressionLearner(), 2, 1)
            w.fit_model(modelo, w.data)
            columnas.append([v.name for v in modelo._domain.attributes])
        self.assertEqual(columnas[1], columnas[0])
        self.assertEqual(columnas[0], ["lag1", "lag2", "temp_t-1", "lluvia_t-1"])
        np.testing.assert_allclose(salidas[1], salidas[0], rtol=1e-9)
        # el aviso de exógenas tampoco cuenta la variable temporal
        self.prepara(ar=2, exog=1)
        sin = barajada.transform(Domain([barajada.domain["Fecha"]],
                                        barajada.domain.class_vars))
        self.send_signal(self.entradas.time_series,
                         Timeseries.from_data_table(sin))
        self.assertTrue(w.Warning.no_exog_variables.is_shown())


if __name__ == "__main__":
    unittest.main()
