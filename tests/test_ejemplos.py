# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Gualberto Asencio Cortés
# Part of orange_gualbe_ts. See the LICENSE and NOTICE files for details.

"""Los workflows de Help → Example Workflows, abiertos con los widgets de verdad.

La primera parte vale para cualquier add-on del grupo; ``comprueba_contenido`` contrasta
lo que dicen las notas de estos ejemplos con lo que calculan.
"""
import os
import sys
from xml.etree import ElementTree

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "assets"))

import ejemplos_lienzo as lienzo  # noqa: E402  (antes que nada de Orange)
from generar_ejemplos import EJEMPLOS  # noqa: E402

from orangecanvas.preview.scanner import preview_parse, scheme_svg_thumbnail  # noqa: E402
from orangecanvas.registry import set_global_registry  # noqa: E402

MAXIMO = 15         # segundos para abrir cada uno, con margen para un ordenador ocupado
fallos = 0


def check(bien, texto):
    global fallos
    print("  ✔" if bien else "  FAIL", texto, flush=True)
    fallos += not bien


def nodo(esquema, titulo):
    (n,) = [n for n in esquema.nodes if n.title == titulo]
    return esquema.widget_for_node(n)


# ------------------------------------------------------- común a los add-ons
set_global_registry(lienzo.REGISTRO)
ficheros = sorted(f for f in os.listdir(lienzo.CARPETA) if f.endswith(".ows"))
check(len(ficheros) >= 3, f"hay al menos tres ejemplos ({len(ficheros)})")
check(ficheros == sorted(e["fichero"] for e in EJEMPLOS), "son los del generador")
usados, titulos, abiertos = set(), set(), {}
for ejemplo in EJEMPLOS:
    print(ejemplo["fichero"])
    ruta = os.path.join(lienzo.CARPETA, ejemplo["fichero"])
    arbol = ElementTree.parse(ruta)
    titulo, descripcion, _ = preview_parse(ruta)
    check(titulo == ejemplo["titulo"] and descripcion == ejemplo["descripcion"],
          "título y descripción")
    titulos.add(titulo)
    check(len(arbol.findall(".//annotations/text")) == len(ejemplo["notas"]) > 0, "notas")
    miniatura = scheme_svg_thumbnail(ruta)
    check(miniatura.count("<path") > len(ejemplo["nodos"]), "Orange le genera la miniatura")
    personales = lienzo.rutas_personales(ruta)
    check(not personales, f"sin rutas personales {personales or ''}")

    esquema, errores, segundos = lienzo.abre(ruta)
    check(not errores, f"se carga entero {errores or ''}")
    check((len(esquema.nodes), len(esquema.links))
          == (len(ejemplo["nodos"]), len(ejemplo["enlaces"])), "están los nodos y los enlaces")
    check(all(e.enabled for e in esquema.links), "enlaces activos")
    problemas = lienzo.revisa(esquema, ejemplo.get("avisos", ()), ejemplo.get("vacios", ()))
    check(not problemas, f"salidas con datos y sin errores {problemas or ''}")
    faltan = {n.title: lienzo.ajustes_que_faltan(esquema).get(n.title)
              for n in esquema.nodes if lienzo.es_propio(n)}
    check(not any(faltan.values()), f"fija todos los ajustes del add-on {faltan if any(faltan.values()) else ''}")
    enviados = [id(v) for e in esquema.links
                for v in esquema.signal_manager.link_contents(e).values()]
    lienzo.espera(esquema, calma=1)
    check(enviados == [id(v) for e in esquema.links
                       for v in esquema.signal_manager.link_contents(e).values()],
          "al dar por abierto el flujo ya había acabado todo el cálculo")
    check(segundos < MAXIMO, f"se abre en {segundos:.1f} s")
    usados |= {n.description.qualified_name for n in esquema.nodes if lienzo.es_propio(n)}
    abiertos[ejemplo["fichero"]] = esquema
propios = {w.qualified_name for w in lienzo.REGISTRO.widgets()
           if w.qualified_name.startswith(f"orangecontrib.{lienzo.PAQUETE}.")}
check(usados == propios, f"entre todos usan todos los widgets {propios - usados or ''}")
check(len(titulos) == len(EJEMPLOS), "títulos distintos")


# ---------------------------------------------------------- lo de este add-on
def recibe(esquema, titulo, entrada="Data"):
    """Lo que llega a una entrada de un nodo."""
    (valor,) = [v for enlace in esquema.links if enlace.sink_node.title == titulo
                and enlace.sink_channel.name == entrada
                for v in esquema.signal_manager.link_contents(enlace).values()]
    return valor


def notas(modelo, medida):
    """Una medida de cada modelo en la tabla de resultados de un widget."""
    from AnyQt.QtCore import Qt
    cabecera = [modelo.headerData(j, Qt.Orientation.Horizontal)
                for j in range(modelo.columnCount())]
    return {modelo.headerData(i, Qt.Orientation.Vertical):
            float(modelo.data(modelo.index(i, cabecera.index(medida))))
            for i in range(modelo.rowCount())}


def comprueba_espera():
    """`espera` no puede volver mientras un widget calcula en otro hilo."""
    import time
    from orangecontrib.orange_gualbe_ts.widgets import owtimefeatures
    original = owtimefeatures.add_features
    fin = []

    def lenta(*a, **k):
        time.sleep(1.5)
        resultado = original(*a, **k)
        fin.append(time.monotonic())
        return resultado

    owtimefeatures.add_features = lenta
    try:
        esquema, _, segundos = lienzo.abre(
            os.path.join(lienzo.CARPETA, "5-aplicar-a-datos-nuevos.ows"))
    finally:
        owtimefeatures.add_features = original
    # Dos constructores encadenados: el segundo espera las definiciones del primero
    check(len(fin) >= 2 and fin[-1] < time.monotonic() and segundos > 1.5
          and not lienzo.revisa(esquema),
          f"la espera incluye los cálculos en segundo plano ({segundos:.1f} s)")


def comprueba_contenido():
    import numpy as np
    import pandas as pd
    print("Lo que dicen las notas")
    lag, indicadores, pronostico, comparar, nuevos = (
        abiertos[e["fichero"]] for e in EJEMPLOS)
    tienda = pd.read_csv(os.path.join(lienzo.CARPETA, "heladeria.csv"), parse_dates=["Fecha"])
    ventas, publicidad = tienda["c#Ventas"], tienda["Publicidad"]

    # 1
    mini = pd.read_csv(os.path.join(lienzo.CARPETA, "mini.csv"))
    check(len(mini) == 10 and list(mini.Fecha[mini.Ventas.isna()]) == ["2026-03-08"],
          "1: diez días y un hueco el 8 de marzo")
    widget = nodo(lag, "Variables Lag/Lead")
    check(widget.Warning.stale_output.is_shown() and recibe(lag, "Data Table") is None,
          "1: al abrir avisa de que falta pulsar Aplicar")
    from AnyQt.QtWidgets import QPushButton
    (boton,) = [b for b in widget.findChildren(QPushButton) if b.text() == "Aplicar"]
    boton.click()
    lienzo.espera(lag)
    tabla = recibe(lag, "Data Table")
    check(not lienzo.revisa(lag), "1: al pulsarlo desaparece el aviso y llega la tabla")
    check([a.name for a in tabla.domain.attributes]
          == ["Fecha", "Ventas_t-2", "Ventas_t-1", "Ventas", "Ventas_t+1"], "1: sus columnas")
    check(all(np.array_equal(tabla.get_column(f"Ventas_t{-k:+d}"),
                             mini.Ventas.shift(k), equal_nan=True) for k in (2, 1, -1)),
          "1: t-1 es ayer y t+1, mañana")

    # 2
    tabla = recibe(indicadores, "Data Table")
    media = ventas.shift(1).rolling(7, min_periods=1).mean()
    check(np.allclose(tabla.get_column("media_semana"), media, equal_nan=True),
          "2: media de los 7 días anteriores, sin contar hoy")
    alerta = (ventas < 0.7 * media) & (publicidad.shift(1) == 0) & (publicidad.shift(2) == 0)
    # con dos días de pasado como mínimo: antes no se sabe si hubo publicidad
    check(np.array_equal(tabla.get_column("alerta")[2:] == 1, alerta[2:]) and alerta.sum() > 0,
          f"2: alerta, los días que dice la nota ({alerta.sum()})")
    grafo = nodo(indicadores, "Grafo de Dependencias de Variables")
    check(grafo.selected_name == "alerta" and "ritmo" in grafo.details.toPlainText()
          and "efecto_pub" in grafo.details.toPlainText(), "2: el grafo tiene marcada alerta")
    check(set(tienda.Fecha.dt.year) == {2024, 2025}, "2: ventas de 2024 y 2025")

    # 3
    serie = recibe(pronostico, "Con una semana de pasado", "Time series")
    ultimo = pd.Timestamp(serie.time_values[-1], unit="s")
    valores = {}
    for titulo in ("Con una semana de pasado", "Con un día de pasado"):
        grafico = nodo(pronostico, titulo)
        check([[v.name for v in vs] for vs in grafico.attrs] == [["Ventas"]]
              and grafico.forecast is not None, f"3: «{titulo}» dibuja Ventas y su pronóstico")
        valores[titulo] = recibe(pronostico, titulo, "Forecast").get_column("Ventas (forecast)")
    semana, dia = valores.values()
    dias = pd.date_range(ultimo, periods=15)[1:].dayofweek
    check(len(semana) == len(dia) == 14
          and [dias[7 * i + semana[7 * i:7 * i + 7].argmax()] for i in (0, 1)] == [6, 6],
          "3: con T = 7, el máximo de cada semana cae en domingo")
    check(np.ptp(dia[7:]) < 5 < 20 < np.ptp(semana[7:]) and (np.diff(dia) > 0).all(),
          "3: con T = 1, se aplana")

    # 4
    evaluacion = nodo(comparar, "Model Evaluation")
    rmse = notas(evaluacion.model, "RMSE")
    check(round(rmse["Solo ventas"]) == 28 and round(rmse["Ventas y exógenas"]) == 15
          and rmse["ARIMA"] > rmse["Solo ventas"], f"4: RMSE {rmse}")
    modelo = nodo(comparar, "Ventas y exógenas").learner
    columnas = [a.name.split("=")[0] for a in modelo.model.domain.attributes]
    check({c.split("_t-")[0] for c in columnas if not c.startswith("lag")}
          == {"Temperatura", "Publicidad", "Festivo"}
          and all(c.startswith("lag") or "_t-" in c for c in columnas),
          "4: las exógenas, siempre de días anteriores")
    # Ventas de más frente al mismo día de las semanas vecinas, k días tras la publicidad
    exceso = ventas - (ventas.shift(7) + ventas.shift(-7)) / 2
    efecto = {k: exceso[publicidad.shift(k) > 0].mean() - exceso[publicidad.shift(k) == 0].mean()
              for k in range(8)}
    check(efecto[1] > efecto[2] > 5 and all(abs(efecto[k]) < 5 for k in efecto if k not in (1, 2)),
          "4: la publicidad se nota uno y dos días después")
    from Orange.data import Domain
    from orangecontrib.timeseries import Timeseries, model_evaluation
    dominio = evaluacion.data.domain
    sin = evaluacion.data.transform(Domain(
        [a for a in dominio.attributes if a.name != "Publicidad"], dominio.class_vars))
    sin = Timeseries.from_data_table(sin, time_attr=sin.domain["Fecha"])
    peor = model_evaluation(sin, [modelo.copy()], 20, 1)[1][1]
    check(peor > rmse["Ventas y exógenas"] + 5,
          f"4: y es la que mejora el pronóstico (sin ella, {peor:.1f})")
    evaluacion.controls.forecast_steps.setValue(7)
    evaluacion.commit.now()
    rmse = notas(evaluacion.model, "RMSE")
    check(rmse["Ventas y exógenas"] > rmse["Solo ventas"],
          f"4: con 7 pasos la ventaja desaparece {rmse}")

    # 5
    bien, mal = nodo(nuevos, "Bien: con el Constructor"), nodo(nuevos, "Mal: sin el Constructor")
    errores = []
    for widget in (bien, mal):
        real = widget.data.get_column("Ventas")
        previsto = np.ravel(widget.predictors[0].results.predicted)
        errores.append(np.sqrt(np.mean((real - previsto) ** 2)))
    check([round(e) for e in errores] == [20, 36] and not lienzo.mensajes(mal),
          f"5: RMSE {errores}, y el malo sin avisos")
    entrena, prueba = recibe(nuevos, "Linear Regression"), bien.data
    fechas = [pd.to_datetime(t.get_column("Fecha"), unit="s") for t in (entrena, prueba)]
    check(fechas[0].max() < fechas[1].min(), "5: ajusta con 2024 y predice 2025")
    check([a.name for a in entrena.domain.attributes]
          == ["Publicidad", "Festivo", "media_semana", "mismo_dia", "efecto_pub"],
          "5: ni la fecha ni la temperatura del día son atributos")
    futuro = pd.Series(prueba.get_column("Ventas"))
    check(np.allclose(prueba.get_column("mismo_dia"), futuro.shift(7), equal_nan=True)
          and np.allclose(prueba.get_column("media_semana"),
                          futuro.shift(1).rolling(7, min_periods=1).mean(), equal_nan=True),
          "5: las variables solo usan días anteriores")


comprueba_espera()
comprueba_contenido()
print("OK" if not fallos else f"FAIL: {fallos}", flush=True)
lienzo.termina(1 if fallos else 0)
