# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Gualberto Asencio Cortés
# Part of orange_gualbe_ts. See the LICENSE and NOTICE files for details.
"""Ejercicios del manual: monta cada flujo en Orange, lo ejecuta y guarda el
.ows (en manual/ejercicios), las capturas y las cifras que cita el texto.

Uso: python manual/fuentes/ejercicios.py CARPETA_DE_IMAGENES [1 2 3…]"""
import json
import os
import sys

from lienzo import EJERCICIOS, Flujo, app, captura, control, esperar, tabla

import numpy as np
from AnyQt.QtCore import QItemSelectionModel, Qt
from AnyQt.QtGui import QImage, QPainter
from AnyQt.QtWidgets import QPushButton, QTableView
from Orange.evaluation import MAE, R2, RMSE

IMG = sys.argv[1]
os.makedirs(IMG, exist_ok=True)
PASADO, FUTURO = 0, 1


def img(nombre):
    return os.path.join(IMG, nombre + ".png")


def resultados(n, **cifras):
    with open(os.path.join(IMG, f"ej{n}.json"), "w") as f:
        json.dump(cifras, f, ensure_ascii=False, indent=1)


# --- acciones que hace el usuario ------------------------------------------
def operacion(w, variables, ventana, direccion):
    seleccion = w.var_view.selectionModel()
    seleccion.clearSelection()
    for i, v in enumerate(w.var_model):
        if v.name in variables:
            seleccion.select(w.var_model.index(i), QItemSelectionModel.Select)
    w.controls.window_size.setValue(ventana)
    w.controls.direction.buttons[direccion].click()
    w.add_op_button.click()


def aplica(w):
    control(w, QPushButton, "Aplicar").click()


def define(w, *definiciones):
    for nombre, expresion, *meta in definiciones:
        control(w, QPushButton, "Nueva").click()
        w.name_edit.setText(nombre)
        w.expression_edit.setText(expresion)
        w.meta_check.setChecked(bool(meta))
        w._on_edited()
    w.apply_button.click()


def columnas(w, atributos, objetivo, metas=()):
    dominio = {v.name: v for v in w.data.domain.variables + w.data.domain.metas}
    for modelo in (w.available_attrs, w.used_attrs, w.class_attrs, w.meta_attrs):
        modelo[:] = []
    w.used_attrs[:] = [dominio[a] for a in atributos]
    w.class_attrs[:] = [dominio[objetivo]]
    w.meta_attrs[:] = [dominio[m] for m in metas]
    usadas = {*atributos, objetivo, *metas}
    w.available_attrs[:] = [v for n, v in dominio.items() if n not in usadas]
    w.commit.now()


def prediccion(w, nombre="", ar=3, exog=0, pasos=3):
    w.controls.ar_order.setValue(ar)
    w.controls.exog_ar_order.setValue(exog)
    w.controls.forecast_steps.setValue(pasos)
    w.name_lineedit.setText(nombre)
    w.learner_name = nombre
    w.apply.now()


def evalua(w, cortes, pasos):
    w.n_folds, w.forecast_steps = cortes, pasos
    w.commit.now()
    esperar(0.2)
    modelo = w.model
    cab = [modelo.headerData(j, Qt.Horizontal) for j in range(modelo.columnCount())]
    return [["Modelo", *cab]] + [
        [modelo.headerData(i, Qt.Vertical)]
        + [v if isinstance(v, str) else float(v) for v in fila]
        for i, fila in enumerate(modelo)]


def grafica(w, *variables, desde=None):
    """Line Chart con una gráfica por variable, ampliada desde una fecha."""
    for editor in w._editors[::-1]:
        w._remove_editor(editor)
    for v in variables:
        w._add_editor({"vars": [w.data.domain[v]]})
    if desde is not None:
        w.setAttribute(Qt.WA_DontShowOnScreen)
        w.show()
        esperar(0.3)
        t = w.data.time_values
        import pyqtgraph as pg
        for item in w._graph.ci.items:
            if isinstance(item, pg.PlotItem):
                item.enableAutoRange(x=False, y=False)
                fin = t[-1] + (t[-1] - t[-2]) * getattr(w, "_futuro", 1)
                item.setXRange(t[desde], fin, padding=0.02)
                y = w.data.get_column(variables[0])[desde:]
                holgura = 0.35 * (np.nanmax(y) - np.nanmin(y))
                item.setYRange(np.nanmin(y) - holgura, np.nanmax(y) + holgura)


def tabla_img(w, nombre, tamaño):
    w.controlAreaVisible = False
    vista = next((v for v in w.findChildren(QTableView)), None)
    vista.resizeColumnsToContents()
    return captura(w, img(nombre), tamaño)


# --- 1. Preparar la serie ---------------------------------------------------
def ej1():
    f = Flujo("Ejercicio 1. Cargar una serie y verla",
              "Manual de orange_gualbe_ts")
    fich = f.fichero("f", "heladeria.csv", 100, 150, "Ventas")
    f.pon("t", "Form Timeseries", 260, 150)
    f.pon("l", "Line Chart", 430, 70)
    f.pon("d", "Data Table", 430, 230)
    f.une(("f", "Data", "t", "Data"), ("t", "Time series", "l", "Time series"),
          ("t", "Time series", "d", "Data"))
    grafica(f.w["l"], "Ventas", "Temperatura")
    f.lienzo(img("ej1_flujo"))
    captura(fich, img("ej1_file"), (560, 600),
            [(fich.file_combo, -40, None), (fich.domain_editor, 285, 148),
             (fich.apply_button, 14, None)])
    captura(f.w["t"], img("ej1_form"))
    captura(f.w["l"], img("ej1_linea"), (980, 460))
    tabla_img(f.w["d"], "ej1_tabla", (560, 300))
    datos = f.w["d"].input.table if hasattr(f.w["d"], "input") else f.w["l"].data
    v = datos.get_column("Ventas")
    resultados(1, dominio=str(f.w["l"].data.domain), filas=len(datos),
               minimo=float(v.min()), maximo=float(v.max()),
               media=float(v.mean()))
    f.guarda("ejercicio1.ows")


# --- 2. Variables Lag/Lead con una tabla pequeña -----------------------------
def ej2():
    f = Flujo("Ejercicio 2. Retardos y adelantos", "Manual de orange_gualbe_ts")
    f.fichero("f", "mini.csv", 100, 100)
    f.pon("t", "Form Timeseries", 260, 100)
    g = f.pon("g", "Variables Lag/Lead", 420, 100)
    f.pon("d", "Data Table", 580, 100)
    f.une(("f", "Data", "t", "Data"), ("t", "Time series", "g", "Time series"),
          ("g", "Time series", "d", "Data"))
    operacion(g, ["Ventas"], 2, PASADO)
    operacion(g, ["Ventas"], 1, FUTURO)
    captura(g, img("ej2_pendiente"), (440, 560))
    aplica(g)
    f.listo()
    f.lienzo(img("ej2_flujo"))
    captura(g, img("ej2_widget"), (530, 560),
            [(g.var_view, -18, 16), (g.controls.window_size, 42, None),
             (g.controls.direction.buttons[0], -18, None),
             (g.add_op_button, -18, None), (g.ops_widget, -18, 16),
             (control(g, QPushButton, "Aplicar"), -26, None)])
    tabla_img(f.w["d"], "ej2_tabla", (560, 330))
    resultados(2, tabla=tabla(f.w["d"].input.table), estado=g.status_label.text())
    f.guarda("ejercicio2.ows")


# --- 3. Un modelo para mañana con tus propios retardos -----------------------
def ej3():
    f = Flujo("Ejercicio 3. Un modelo para mañana", "Manual de orange_gualbe_ts")
    f.fichero("f", "heladeria.csv", 90, 170)
    f.pon("t", "Form Timeseries", 230, 170)
    g = f.pon("g", "Variables Lag/Lead", 380, 170)
    c = f.pon("c", "Select Columns", 530, 170)
    r = f.pon("r", "Select Rows", 680, 170)
    ts = f.pon("ts", "Test and Score", 900, 260)
    f.une(("f", "Data", "t", "Data"), ("t", "Time series", "g", "Time series"))
    operacion(g, ["Ventas"], 6, PASADO)
    operacion(g, ["Publicidad"], 1, PASADO)
    operacion(g, ["Ventas"], 1, FUTURO)
    aplica(g)
    f.une(("g", "Time series", "c", "Data"))
    atributos = [v.name for v in c.data.domain.variables
                 if v.name not in ("Fecha", "Ventas_t+1")]
    columnas(c, atributos, "Ventas_t+1", ["Fecha"])
    f.une(("c", "Data", "r", "Data"))
    r.remove_all()
    operadores = [str(o) for o in r.operator_names[type(r.data.domain["Fecha"])]]
    # la fecha se escribe en el control, como haría el usuario
    from AnyQt.QtCore import QDateTime
    r.add_row(r.data.domain["Fecha"], operadores.index("is below"))
    fecha = r.cond_list.cellWidget(0, 2)
    for hijo in getattr(fecha, "controls", [fecha]):
        if hasattr(hijo, "setDateTime"):
            hijo.setDateTime(QDateTime.fromString("2025-07-01", "yyyy-MM-dd"))
    r.conditions_changed()
    r.commit.now()
    f.listo()
    f.pon("k", "Constant", 680, 290)
    f.pon("lr", "Linear Regression", 680, 400)
    rf = f.pon("rf", "Random Forest", 680, 510)
    rf.controls.use_random_state.click()        # «Replicable training»
    ts.resampling = ts.TestOnTest
    f.une(("r", "Matching Data", "ts", "Data"),
          ("r", "Unmatched Data", "ts", "Test Data"),
          ("k", "Learner", "ts", "Learner"), ("lr", "Learner", "ts", "Learner"),
          ("rf", "Learner", "ts", "Learner"))
    f.lienzo(img("ej3_flujo"))
    captura(g, img("ej3_lag"), (440, 560))
    captura(c, img("ej3_columnas"), (620, 620))
    captura(r, img("ej3_filas"), (620, 330))
    captura(ts, img("ej3_test"), (900, 480))

    def notas():
        s = {}
        for ranura in ts.learners.values():
            x = getattr(ranura.results, "value", ranura.results)
            s[ranura.learner.name] = [float(m(x)[0]) for m in (RMSE, MAE, R2)]
        return s
    base = notas()
    n = [len(ts.data), len(ts.test_data)]
    f.guarda("ejercicio3.ows")
    # «Da un paso más»: el festivo de mañana se sabe hoy
    operacion(g, ["Festivo"], 1, FUTURO)
    aplica(g)
    f.listo()
    columnas(c, atributos + ["Festivo_t+1"], "Ventas_t+1", ["Fecha"])
    f.listo()
    esperar(0.5)
    f.listo()
    resultados(3, base=base, festivo=notas(), filas=n, atributos=atributos,
               condicion=str(r.conditions), n2=[len(ts.data), len(ts.test_data)])


# --- 4. Primeras expresiones -------------------------------------------------
def ej4():
    f = Flujo("Ejercicio 4. Primeras expresiones", "Manual de orange_gualbe_ts")
    f.fichero("f", "mini.csv", 100, 100)
    c = f.pon("c", "Constructor de Variables Temporales", 290, 100)
    f.pon("d", "Data Table", 480, 100)
    f.une(("f", "Data", "c", "Data"), ("c", "Data", "d", "Data"))
    define(c, ("ayer", "shift(Ventas, -1)"), ("media3", "mean(Ventas, -2, 0)"),
           ("cuantos", "count(Ventas, -2, 0)"),
           ("cambio", "round(100 * (Ventas / ayer - 1), 1)"),
           ("sube", "1 if Ventas > ayer else 0"))
    f.listo()
    f.lienzo(img("ej4_flujo"))
    c._select_row(1)
    captura(c, img("ej4_widget"), (680, 560),
            [(c.view, -18, 38), (control(c, QPushButton, "Nueva"), -18, None),
             (c.name_edit, -18, None), (c.expression_edit, -18, None),
             (c.temporal_combo, -40, None), (c.detail_label, -18, 10),
             (c.apply_button, -26, None)])
    tabla_img(f.w["d"], "ej4_tabla", (620, 330))
    resultados(4, tabla=tabla(f.w["d"].input.table),
               estados=[list(s) for s in c.model.states])
    f.guarda("ejercicio4.ows")


# --- 5. Indicadores de negocio y grafo ---------------------------------------
INDICADORES = [
    ("media_semana", "mean(Ventas, -7, -1)"),
    ("ritmo", "Ventas / media_semana"),
    ("efecto_pub", "(2 * shift(Publicidad, -1) + shift(Publicidad, -2)) / 3"),
    ("calor", "max(Temperatura, -2, 0)"),
    ("es_festivo", '1 if Festivo == "sí" else 0'),
    ("puente", "max(es_festivo, -1, 1)"),
    ("alerta", "1 if ritmo < 0.7 and efecto_pub == 0 else 0"),
    ("lag", "shiftBatch(Ventas, 14)")]


def ej5():
    f = Flujo("Ejercicio 5. Indicadores de negocio y grafo",
              "Manual de orange_gualbe_ts")
    f.fichero("f", "heladeria.csv", 100, 150, "Ventas")
    f.pon("t", "Form Timeseries", 260, 150)
    c = f.pon("c", "Constructor de Variables Temporales", 430, 150)
    f.pon("d", "Data Table", 620, 70)
    g = f.pon("g", "Grafo de Dependencias de Variables", 620, 230)
    f.une(("f", "Data", "t", "Data"), ("t", "Time series", "c", "Data"),
          ("c", "Data", "d", "Data"),
          ("c", "Variable Definitions", "g", "Variable Definitions"))
    # con el error a propósito: Temperatra
    con_error = [(n, e.replace("Temperatura", "Temperatra")) for n, e in INDICADORES]
    define(c, *con_error)
    f.listo()
    c._select_row(3)
    captura(c, img("ej5_error"), (680, 600))
    error = c.model.states[3][0]
    c._select_row(3)
    c.expression_edit.setText(INDICADORES[3][1])
    c._on_edited()
    c.apply_button.click()
    f.listo()
    captura(c, img("ej5_widget"), (680, 600))
    f.lienzo(img("ej5_flujo"))
    g._select_name("alerta")
    captura(g, img("ej5_grafo_sel"), (960, 520), [
        (g.variable_combo, -40, None), (g.details, -18, 16),
        (g.controls.group_lags, -10, None), (g.view, 20, 20)])
    escena = g.export_scene
    zona = escena.sceneRect()
    lamina = QImage(int(zona.width() * 3), int(zona.height() * 3), QImage.Format_RGB32)
    lamina.fill(Qt.white)
    pintor = QPainter(lamina)
    pintor.setRenderHint(QPainter.Antialiasing)
    escena.render(pintor)
    pintor.end()
    lamina.save(img("ej5_grafo"))
    datos = f.w["d"].input.table
    alerta = datos.get_column("alerta")
    fechas = [str(datos[i]["Fecha"]) for i in np.flatnonzero(alerta == 1)]
    tabla_img(f.w["d"], "ej5_tabla", (900, 330))
    resultados(5, error=error, estados=[s[0] for s in c.model.states],
               alertas=fechas, nuevas=len(datos.domain.attributes) - 4,
               filas=tabla(datos, range(9), [
                   "Fecha", "Ventas", "media_semana", "ritmo", "efecto_pub",
                   "calor", "puente", "alerta"]),
               dominio=str(datos.domain))
    f.guarda("ejercicio5.ows")
    # «Da un paso más»: otro umbral
    c._select_row(6)
    c.expression_edit.setText(INDICADORES[6][1].replace("0.7", "0.8"))
    c._on_edited()
    c.apply_button.click()
    f.listo()
    esperar(0.3)
    with open(os.path.join(IMG, "ej5.json")) as cifras:
        previas = json.load(cifras)
    alerta = f.w["d"].input.table.get_column("alerta")
    resultados(5, **previas, alertas_08=int((alerta == 1).sum()))


# --- 6. Reutilizar definiciones y modelos ------------------------------------
def ej6():
    f = Flujo("Ejercicio 6. Reutilizar definiciones y modelos",
              "Manual de orange_gualbe_ts")
    f.fichero("f", "heladeria.csv", 90, 90, "Ventas")
    f.pon("t", "Form Timeseries", 230, 90)
    c = f.pon("c", "Constructor de Variables Temporales", 390, 90)
    s = f.pon("s", "Select Columns", 560, 90)
    f.pon("lr", "Linear Regression", 700, 90)
    f.fichero("f2", "heladeria_playa.csv", 90, 260, "Ventas")
    f.pon("t2", "Form Timeseries", 230, 260)
    p = f.pon("p", "Predictions", 870, 260)
    f.une(("f", "Data", "t", "Data"), ("t", "Time series", "c", "Data"))
    define(c, ("media_semana", "mean(Ventas, -7, -1)"),
           ("mismo_dia", "shift(Ventas, -7)"),
           ("efecto_pub", "(2 * shift(Publicidad, -1) + shift(Publicidad, -2)) / 3"),
           ("es_festivo", '1 if Festivo == "sí" else 0'))
    f.une(("c", "Data", "s", "Data"))
    atributos = ["media_semana", "mismo_dia", "efecto_pub", "es_festivo"]
    columnas(s, atributos, "Ventas", ["Fecha"])
    f.une(("s", "Data", "lr", "Data"), ("lr", "Model", "p", "Predictors"),
          ("f2", "Data", "t2", "Data"))

    def notas():
        real = p.data.get_column("Ventas")
        pred = np.ravel(p.predictors[0].results.predicted)
        return [float(np.sqrt(np.mean((real - pred) ** 2))),
                float(np.mean(np.abs(real - pred))),
                float(1 - np.sum((real - pred) ** 2)
                      / np.sum((real - real.mean()) ** 2)), pred[:10].tolist()]
    # lo que NO hay que hacer: Predictions quita el objetivo de la tabla, y las
    # variables que usan su pasado se quedan sin datos
    f.une(("t2", "Time series", "p", "Data"))
    directo = notas()
    f.scheme.remove_link(f.scheme.find_links(
        source_node=f.nodos["t2"], sink_node=f.nodos["p"])[0])
    f.listo()
    # definiciones guardadas en un fichero, como hace Save Data
    from Orange.data.io import TabReader
    g = f.pon("sd", "Save Data", 230, 400)
    f.nodos["sd"].position = (560, 390)
    f.une(("c", "Variable Definitions", "sd", "Data"))
    TabReader.write_file(os.path.join(EJERCICIOS, "definiciones.tab"), g.data)
    f.fichero("fd", "definiciones.tab", 230, 390)
    c2 = f.pon("c2", "Constructor de Variables Temporales", 390, 260)
    f.une(("t2", "Time series", "c2", "Data"),
          ("fd", "Data", "c2", "Variable Definitions"), ("c2", "Data", "p", "Data"))
    f.lienzo(img("ej6_flujo"))
    captura(s, img("ej6_columnas"), (620, 520))
    captura(p, img("ej6_pred"), (1080, 460))
    captura(c2, img("ej6_reutiliza"), (680, 460))
    resultados(6, filas=len(p.data), definiciones=tabla(g.data), directo=directo,
               bien=notas(), coef=dict(zip(
                   [a.name for a in f.w["lr"].model.domain.attributes],
                   map(float, f.w["lr"].model.coefficients))),
               estado=[list(x) for x in c2.model.states])
    f.guarda("ejercicio6.ows")


# --- 7. Primer pronóstico ----------------------------------------------------
def ej7():
    f = Flujo("Ejercicio 7. Primer pronóstico", "Manual de orange_gualbe_ts")
    f.fichero("f", "heladeria.csv", 90, 100, "Ventas")
    f.pon("t", "Form Timeseries", 230, 100)
    f.pon("lr", "Linear Regression", 230, 250)
    w = f.pon("p", "Predicción vía Regresión", 400, 170)
    li = f.pon("l", "Line Chart", 580, 100)
    f.pon("d", "Data Table", 580, 250)
    f.une(("f", "Data", "t", "Data"), ("t", "Time series", "p", "Time series"),
          ("lr", "Learner", "p", "Learner"), ("t", "Time series", "l", "Time series"),
          ("p", "Forecast", "l", "Forecast"), ("p", "Forecast", "d", "Data"))
    prediccion(w, "", 7, 0, 14)
    f.listo()
    f.lienzo(img("ej7_flujo"))
    li._futuro = 15
    marcas = [(w.name_lineedit, -16, None), (w.controls.ar_order, 9, None),
              (w.controls.exog_ar_order, 9, None), (w.learner_label, -16, None),
              (w.controls.forecast_steps, 64, None),
              (w.controls.forecast_confint, 14, None)]
    captura(w, img("ej7_widget"), None, marcas)
    grafica(li, "Ventas", desde=-56)
    captura(li, img("ej7_t7"), (980, 380))
    pron7 = tabla(f.w["d"].input.table)
    tabla_img(f.w["d"], "ej7_tabla", (620, 470))
    f.guarda("ejercicio7.ows")
    prediccion(w, "", 1, 0, 14)
    f.listo()
    grafica(li, "Ventas", desde=-56)
    captura(li, img("ej7_t1"), (980, 380))
    pron1 = tabla(f.w["d"].input.table)
    resultados(7, t7=pron7, t1=pron1)


# --- 8. Exógenas y comparación -----------------------------------------------
def ej8():
    f = Flujo("Ejercicio 8. Publicidad y comparación de modelos",
              "Manual de orange_gualbe_ts")
    f.fichero("f", "heladeria.csv", 80, 690, "Ventas")
    f.pon("t", "Form Timeseries", 230, 690)
    f.pon("lr", "Linear Regression", 210, 90)
    rf = f.pon("rf", "Random Forest", 210, 330)
    rf.controls.use_random_state.click()        # «Replicable training»
    a = f.pon("a", "Predicción vía Regresión", 430, 40, "Lineal, solo ventas")
    b = f.pon("b", "Predicción vía Regresión", 430, 150, "Lineal, exógenas 2")
    c = f.pon("c", "Predicción vía Regresión", 430, 260, "Lineal, exógenas 7")
    d = f.pon("d", "Predicción vía Regresión", 430, 370, "Bosque, exógenas 7")
    ar = f.pon("ar", "ARIMA Model", 430, 480)
    va = f.pon("va", "VAR Model", 430, 590)
    e = f.pon("e", "Model Evaluation", 640, 690)
    f.une(("f", "Data", "t", "Data"), ("t", "Time series", "e", "Time series"),
          *[("t", "Time series", k, "Time series")
            for k in ("a", "b", "c", "d", "ar", "va")],
          *[("lr", "Learner", k, "Learner") for k in "abc"],
          ("rf", "Learner", "d", "Learner"),
          *[(k, "Time series model", "e", "Time series model")
            for k in ("a", "b", "c", "d", "ar", "va")])
    prediccion(a, "Lineal, solo ventas", 7, 0)
    prediccion(b, "Lineal, exógenas 2", 7, 2)
    prediccion(c, "Lineal, exógenas 7", 7, 7)
    prediccion(d, "Bosque, exógenas 7", 7, 7)
    va.maxlags = 7
    va.apply.now()
    f.listo()
    r1 = evalua(e, 50, 1)
    f.lienzo(img("ej8_flujo"))
    captura(b, img("ej8_widget"))
    captura(e, img("ej8_eval"), (980, 430))
    f.guarda("ejercicio8.ows")
    resultados(8, uno=r1, siete=evalua(e, 10, 7))


# --- 9. Reto final -----------------------------------------------------------
def ej9():
    f = Flujo("Reto final. Turistas del próximo año", "Manual de orange_gualbe_ts")
    f.fichero("f", "turistas.csv", 80, 500, "Turistas")
    f.pon("t", "Form Timeseries", 210, 500)
    f.pon("lr", "Linear Regression", 210, 60)
    a = f.pon("a", "Predicción vía Regresión", 390, 60, "Lineal, T = 12")
    b = f.pon("b", "Predicción vía Regresión", 390, 180, "Lineal, T = 3")
    ar = f.pon("ar", "ARIMA Model", 390, 375)
    e = f.pon("e", "Model Evaluation", 620, 500)
    li = f.pon("l", "Line Chart", 620, 60)
    f.une(("f", "Data", "t", "Data"), ("t", "Time series", "e", "Time series"),
          *[("t", "Time series", k, "Time series") for k in ("a", "b", "ar")],
          *[("lr", "Learner", k, "Learner") for k in "ab"],
          *[(k, "Time series model", "e", "Time series model")
            for k in ("a", "b", "ar")],
          ("t", "Time series", "l", "Time series"), ("a", "Forecast", "l", "Forecast"))
    prediccion(a, "Lineal, T = 12", 12, 0, 12)
    prediccion(b, "Lineal, T = 3", 3, 0, 12)
    ar.p, ar.d, ar.q = 12, 1, 0
    ar.apply.now()
    f.listo()
    r = evalua(e, 20, 3)
    li._futuro = 13
    grafica(li, "Turistas", desde=-72)
    f.lienzo(img("ej9_flujo"))
    captura(e, img("ej9_eval"), (860, 300))
    captura(li, img("ej9_linea"), (980, 400))
    resultados(9, evaluacion=r)
    f.guarda("ejercicio9_reto.ows")


if __name__ == "__main__":
    for numero in sys.argv[2:] or map(str, range(1, 10)):
        globals()["ej" + numero]()
        print("ejercicio", numero, "hecho", flush=True)
    sys.stdout.flush()
    os._exit(0)     # sin esperar a los hilos de BLAS
