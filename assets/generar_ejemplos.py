# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Gualberto Asencio Cortés
# Part of orange_gualbe_ts. See the LICENSE and NOTICE files for details.

"""Genera los workflows de ejemplo de Help → Example Workflows, con sus datos.

Uso, con el Python de Orange.app (3.40; con la 3.41 no valdrían para la anterior):
    python assets/generar_ejemplos.py [--imagenes CARPETA]

``--imagenes`` guarda además una captura del lienzo de cada uno (en macOS, con
``QT_QPA_PLATFORM=cocoa`` para que salga con la letra del sistema).
"""
import csv
import os
import sys

from ejemplos_lienzo import CARPETA, REPO, abre, datos_del_ejemplo, dibuja, genera

LAG, CONSTRUCTOR, GRAFO, PREDICCION = (
    "OWLagVariables", "OWTimeFeatures", "OWDependencyGraph", "OWRegressionModel")
FECHA = dict(implied_sequence=0, attribute="Fecha")
PASADO, FUTURO = 0, 1


def operacion(variable, ventana, direccion):
    return {"variables": [variable], "window": ventana, "direction": direccion}


def definiciones(**expresiones):
    return dict(definitions=[{"name": n, "expression": e, "meta": False}
                             for n, e in expresiones.items()])


EJEMPLOS = [
    dict(
        fichero="1-retardos-y-adelantos.ows",
        titulo="Utilidades de Series Temporales 1: retardos y adelantos",
        descripcion="Variables Lag/Lead pone en cada fila las ventas de los dos días "
                    "anteriores y las del siguiente, con diez días que se comprueban a ojo.",
        nodos={
            "datos": ("OWFile", None, (100, 200), datos_del_ejemplo("mini.csv")),
            "serie": ("OWTableToTimeseries", None, (270, 200), FECHA),
            "lag": (LAG, None, (440, 200), dict(operations=[
                operacion("Ventas", 2, PASADO), operacion("Ventas", 1, FUTURO)])),
            "tabla": ("OWTable", None, (610, 200), {}),
        },
        enlaces=[("datos", "Data", "serie", "Data"),
                 ("serie", "Time series", "lag", "Time series"),
                 ("lag", "Time series", "tabla", "Data")],
        notas=[(60, 60, 280, 90,
                "Diez días de ventas de una tienda, con un hueco el 8 de marzo. Los datos "
                "son simulados."),
               (380, 60, 330, 90,
                "Empieza aquí: abre Variables Lag/Lead y pulsa Aplicar. Este widget no "
                "calcula nada hasta que se lo pides, y por eso muestra un aviso."),
               (690, 165, 250, 170,
                "Después abre Data Table: Ventas_t-1 son las ventas de ayer y Ventas_t+1, "
                "las de mañana. Donde no hay dato, sale «?»."),
               (60, 290, 560, 60,
                "Ventas_t+1 mira al futuro: sirve como objetivo de un modelo, nunca como "
                "atributo.")],
        avisos=["Pulse 'Aplicar'"], vacios=["Data Table"]),
    dict(
        fichero="2-indicadores-y-grafo.ows",
        titulo="Utilidades de Series Temporales 2: indicadores y su grafo",
        descripcion="El Constructor de Variables Temporales calcula indicadores de una "
                    "heladería con expresiones, y el grafo enseña de qué depende cada uno.",
        nodos={
            "datos": ("OWFile", None, (100, 230), datos_del_ejemplo("heladeria.csv")),
            "serie": ("OWTableToTimeseries", None, (260, 230), FECHA),
            "nuevas": (CONSTRUCTOR, None, (430, 230), definiciones(
                media_semana="mean(Ventas, -7, -1)",
                ritmo="Ventas / media_semana",
                efecto_pub="(2 * shift(Publicidad, -1) + shift(Publicidad, -2)) / 3",
                alerta="1 if ritmo < 0.7 and efecto_pub == 0 else 0")),
            "tabla": ("OWTable", None, (620, 150), {}),
            "grafo": (GRAFO, None, (620, 310), dict(selected_name="alerta")),
        },
        enlaces=[("datos", "Data", "serie", "Data"),
                 ("serie", "Time series", "nuevas", "Data"),
                 ("nuevas", "Data", "tabla", "Data"),
                 ("nuevas", "Variable Definitions", "grafo", "Variable Definitions")],
        notas=[(60, 30, 460, 110,
                "Abre el Constructor: hay cuatro variables nuevas, cada una con su expresión. "
                "mean(Ventas, -7, -1) es la media de los 7 días anteriores, sin contar hoy. "
                "Una variable puede usar otras de la lista."),
               (710, 100, 240, 110,
                "alerta vale 1 si se vende menos del 70 % de la media de los 7 días "
                "anteriores y no hubo publicidad en los dos últimos."),
               (710, 265, 240, 110,
                "Abre el grafo: están marcadas las variables de las que depende alerta. "
                "Pulsa otra para ver las suyas."),
               (60, 330, 380, 70,
                "Ventas diarias simuladas de 2024 y 2025.")]),
    dict(
        fichero="3-pronostico.ows",
        titulo="Utilidades de Series Temporales 3: pronóstico a 14 días",
        descripcion="Predicción vía Regresión convierte una regresión lineal en un modelo de "
                    "series y muestra cuánto importa el tamaño de la ventana de pasado.",
        nodos={
            "datos": ("OWFile", None, (90, 230), datos_del_ejemplo("heladeria_otono.csv")),
            "serie": ("OWTableToTimeseries", None, (240, 230), FECHA),
            "lineal": ("OWLinearRegression", None, (240, 370), {}),
            "p7": (PREDICCION, "Predicción vía Regresión (T = 7)", (440, 90),
                   dict(learner_name="Una semana", ar_order=7, forecast_steps=14)),
            "p1": (PREDICCION, "Predicción vía Regresión (T = 1)", (440, 370),
                   dict(learner_name="Un día", ar_order=1, forecast_steps=14)),
            "g7": ("OWLineChart", "Con una semana de pasado", (640, 170), {}),
            "g1": ("OWLineChart", "Con un día de pasado", (640, 310), {}),
        },
        enlaces=[("datos", "Data", "serie", "Data"),
                 ("serie", "Time series", "p7", "Time series"),
                 ("serie", "Time series", "p1", "Time series"),
                 ("lineal", "Learner", "p7", "Learner"),
                 ("lineal", "Learner", "p1", "Learner"),
                 ("serie", "Time series", "g7", "Time series"),
                 ("serie", "Time series", "g1", "Time series"),
                 ("p7", "Forecast", "g7", "Forecast"),
                 ("p1", "Forecast", "g1", "Forecast")],
        notas=[(50, 20, 330, 110,
                "Predicción vía Regresión aprende con las ventas de los T días anteriores. "
                "Para predecir 14 días seguidos va usando sus propios pronósticos."),
               (720, 115, 230, 130,
                "Abre los dos gráficos y mira el final: con T = 7 el pronóstico repite el "
                "ritmo de la semana, con el máximo en domingo."),
               (720, 280, 230, 90,
                "Con T = 1 el modelo no ve la semana: el pronóstico se aplana.")]),
    dict(
        fichero="4-comparar-modelos.ows",
        titulo="Utilidades de Series Temporales 4: ¿qué modelo acierta más?",
        descripcion="Model Evaluation compara una regresión con y sin variables exógenas y un "
                    "ARIMA, prediciendo siempre días posteriores a los de ajuste.",
        nodos={
            "datos": ("OWFile", None, (90, 310), datos_del_ejemplo("heladeria.csv")),
            "serie": ("OWTableToTimeseries", None, (240, 310), FECHA),
            "lineal": ("OWLinearRegression", None, (240, 170), {}),
            "solo": (PREDICCION, "Solo ventas", (450, 100),
                     dict(learner_name="Solo ventas", ar_order=7)),
            "exog": (PREDICCION, "Ventas y exógenas", (450, 220),
                     dict(learner_name="Ventas y exógenas", ar_order=7, exog_ar_order=7)),
            "arima": ("OWARIMAModel", "ARIMA (1, 0, 0)", (450, 420),
                      dict(learner_name="ARIMA", p=1, d=0, q=0)),
            "nota": ("OWModelEvaluation", None, (660, 310),
                     dict(n_folds=20, forecast_steps=1)),
        },
        enlaces=[("datos", "Data", "serie", "Data"),
                 ("serie", "Time series", "solo", "Time series"),
                 ("serie", "Time series", "exog", "Time series"),
                 ("serie", "Time series", "arima", "Time series"),
                 ("serie", "Time series", "nota", "Time series"),
                 ("lineal", "Learner", "solo", "Learner"),
                 ("lineal", "Learner", "exog", "Learner"),
                 ("solo", "Time series model", "nota", "Time series model"),
                 ("exog", "Time series model", "nota", "Time series model"),
                 ("arima", "Time series model", "nota", "Time series model")],
        notas=[(50, 20, 330, 90,
                "Las exógenas son las demás columnas (temperatura, publicidad y festivos), "
                "siempre de días anteriores."),
               (560, 60, 370, 150,
                "Abre Model Evaluation y compara RMSE, el error típico. Con las exógenas "
                "baja de unas 28 ventas a unas 15: la publicidad se nota uno y dos días "
                "después. Las filas «in-sample» no sirven para comparar: miden los datos "
                "con los que se ajustó el modelo."),
               (560, 400, 370, 110,
                "Son 20 pronósticos del día siguiente, cada uno con un modelo ajustado solo "
                "con días anteriores. Prueba Forecast steps = 7 y pulsa Apply: la ventaja "
                "desaparece."),
               (50, 490, 480, 70,
                "El aviso amarillo de Model Evaluation es normal: AIC y BIC salen «err» porque no se calculan "
                "para una regresión.")],
        avisos=["models failed"]),
    dict(
        fichero="5-aplicar-a-datos-nuevos.ows",
        titulo="Utilidades de Series Temporales 5: aplicar a datos nuevos",
        descripcion="Un modelo ajustado con 2024 predice las ventas de 2025, y se ve por qué "
                    "la tabla nueva debe pasar antes por el Constructor.",
        nodos={
            "d24": ("OWFile", "2024", (90, 130), datos_del_ejemplo("heladeria_2024.csv")),
            "c24": (CONSTRUCTOR, None, (250, 130), definiciones(
                media_semana="mean(Ventas, -7, -1)",
                mismo_dia="shift(Ventas, -7)",
                efecto_pub="(2 * shift(Publicidad, -1) + shift(Publicidad, -2)) / 3")),
            "lineal": ("OWLinearRegression", None, (480, 130), {}),
            "d25": ("OWFile", "2025", (90, 350), datos_del_ejemplo("heladeria_2025.csv")),
            "c25": (CONSTRUCTOR, "Constructor (el mismo)", (430, 350), {}),
            "bien": ("OWPredictions", "Bien: con el Constructor", (660, 350), {}),
            "mal": ("OWPredictions", "Mal: sin el Constructor", (660, 520), {}),
        },
        enlaces=[("d24", "Data", "c24", "Data"),
                 ("c24", "Data", "lineal", "Data"),
                 ("c24", "Variable Definitions", "c25", "Variable Definitions"),
                 ("d25", "Data", "c25", "Data"),
                 ("c25", "Data", "bien", "Data"),
                 ("lineal", "Model", "bien", "Predictors"),
                 ("lineal", "Model", "mal", "Predictors"),
                 ("d25", "Data", "mal", "Data")],
        notas=[(50, 15, 400, 70,
                "El modelo se ajusta solo con 2024. Las expresiones miran a días anteriores, "
                "nunca al futuro."),
               (50, 215, 230, 90,
                "El segundo Constructor recibe las definiciones del primero: no hay que "
                "escribirlas otra vez."),
               (740, 310, 220, 110,
                "Abre Predictions y mira RMSE en la tabla de abajo: el error típico es de "
                "unas 20 ventas."),
               (740, 500, 220, 70,
                "Aquí sube a unas 36, sin ningún aviso."),
               (50, 505, 420, 90,
                "Predictions quita la columna Ventas antes de predecir. Si la tabla llega "
                "sin media_semana ni mismo_dia ya calculadas, se quedan sin datos.")]),
]


def escribe_datos():
    """Los datos del manual, con el papel de cada columna en la cabecera: así File no
    depende de ajustes guardados. ``c#`` es el objetivo y ``m#``, un metadato."""
    def lee(nombre):
        with open(os.path.join(REPO, "manual", "ejercicios", nombre), encoding="utf-8") as f:
            return list(csv.reader(f))

    def escribe(nombre, papeles, filas):
        cabecera = [papeles.get(c, "") + c for c in tienda[0]]
        with open(os.path.join(CARPETA, nombre), "w", encoding="utf-8", newline="") as f:
            csv.writer(f, lineterminator="\n").writerows([cabecera, *filas])

    with open(os.path.join(CARPETA, "mini.csv"), "w", encoding="utf-8", newline="") as f:
        csv.writer(f, lineterminator="\n").writerows(lee("mini.csv"))
    tienda = lee("heladeria.csv")
    escribe("heladeria.csv", {"Ventas": "c#"}, tienda[1:])
    # Solo las ventas: Line Chart dibuja la primera variable de la tabla
    escribe("heladeria_otono.csv", {"Ventas": "c#", **{c: "m#" for c in tienda[0][1:4]}},
            [f for f in tienda[1:] if f[0] >= "2025-09-01"])
    # La temperatura del día no se sabe de antemano: no puede ser un atributo
    papeles = {"Fecha": "m#", "Temperatura": "m#", "Ventas": "c#"}
    for año in ("2024", "2025"):
        escribe(f"heladeria_{año}.csv", papeles, [f for f in tienda[1:] if f[0][:4] == año])


def main():
    imagenes = sys.argv[sys.argv.index("--imagenes") + 1] if "--imagenes" in sys.argv else None
    escribe_datos()
    for ejemplo in EJEMPLOS:
        ruta = genera(ejemplo)
        print(os.path.basename(ruta), os.path.getsize(ruta), "bytes")
        if imagenes:
            esquema, _, segundos = abre(ruta)
            dibuja(esquema, os.path.join(imagenes, ejemplo["fichero"][:-4] + ".png"))
            print(f"  abierto en {segundos:.1f} s")
    sys.stdout.flush()
    os._exit(0)         # sin destruir el lienzo, que a veces cierra Python con un fallo


if __name__ == "__main__":
    main()
