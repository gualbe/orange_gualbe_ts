# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Gualberto Asencio Cortés
# Part of orange_gualbe_ts. See the LICENSE and NOTICE files for details.

"""Cálculo de las variables temporales, sin widgets."""
import gc
import math
import os
import pickle
import subprocess
import sys
import tempfile
import tracemalloc
import weakref

from comun import BLOQUE, REPO, check, cronometro, fin

import numpy as np

from Orange.data import ContinuousVariable, DiscreteVariable, Domain, \
    Instance, StringVariable, Table, TimeVariable
from orangecontrib.timeseries import Timeseries

from orangecontrib.orange_gualbe_ts import timefeatures as tf

NAN = np.nan


# ------------------------------------------------------------- referencias
def ventana(x, i, inf, sup):
    valores = [x[j] for j in range(max(0, i + inf), min(len(x), i + sup + 1))]
    return [v for v in valores if not math.isnan(v)]


REFERENCIA = {
    "sum": math.fsum,
    "mean": lambda v: math.fsum(v) / len(v),
    "count": len, "min": min, "max": max,
    "sd": np.std,
}


def ingenua(x, funcion, inf, sup, filas):
    return np.array([REFERENCIA[funcion](v) if v else NAN
                     for v in (ventana(x, i, inf, sup) for i in filas)])


def tabla(columnas, **kwargs):
    nombres = list(columnas)
    return Table.from_numpy(
        Domain([ContinuousVariable(n) for n in nombres]),
        np.column_stack([np.asarray(columnas[n], dtype=float) for n in nombres]),
        **kwargs)


def anade(data, definiciones):
    """(tabla, {nombre: Definition}) con definiciones = {nombre: expresión}"""
    lista, orden = tf.build(list(definiciones.items()), data.domain)
    resultado, _ = tf.add_features(data, lista, orden)
    return resultado, {d.name: d for d in lista}


def valor(data, expresion):
    resultado, defs = anade(data, {"nueva": expresion})
    if defs["nueva"].error:
        raise ValueError(defs["nueva"].error)
    return resultado.get_column("nueva")


def error(data, expresion):
    return anade(data, {"nueva": expresion})[1]["nueva"].error or ""


def iguales(a, b, rtol=1e-12, atol=0.):
    return np.allclose(a, b, rtol=rtol, atol=atol, equal_nan=True)


rng = np.random.RandomState(0)


# --------------------------------------------------------------- ventanas
def prueba_ventanas():
    limites = [(-1, -1), (0, 0), (2, 2), (-2, 0), (0, 2), (-3, 4), (-24, 0),
               (-30, -6), (5, 40), (-168, 0)]
    for n in (0, 1, 2, 7, 4999, 5000, 5001, 12000):
        x = rng.randn(n) * 10
        if n > 2:
            x[rng.rand(n) < 0.2] = NAN
            x[n // 2:n // 2 + min(60, n // 3)] = NAN
        data = tabla({"x": x})
        filas = range(n)
        if n > 100:     # la referencia es lenta: bordes, bloques y una muestra
            filas = sorted({*range(50), *range(n - 50, n),
                            *(f for b in range(5000, n, 5000)
                              for f in range(b - 45, b + 45) if f < n),
                            *range(n // 2 - 45, n // 2 + 100),
                            *rng.randint(0, n, 150)})
        filas = list(filas)
        for inf, sup in limites:
            for funcion in REFERENCIA:
                expresion = f"{funcion}(x, {inf}, {sup})"
                atol = 1e-12 if funcion in ("sum", "mean", "sd") else 0
                check(iguales(valor(data, expresion)[filas],
                              ingenua(x, funcion, inf, sup, filas), atol=atol),
                      f"{expresion} con {n} filas")
        for k in (-5000, -24, -1, 0, 1, 24, 5000, n, -n):
            esperado = [x[i + k] if 0 <= i + k < n else NAN for i in range(n)]
            check(iguales(valor(data, f"shift(x, {k})"), esperado, 0),
                  f"shift(x, {k}) con {n} filas")


def prueba_ventanas_enormes():
    x = rng.randn(50)
    data = tabla({"x": x})
    check(iguales(valor(data, "sum(x, -1000000, 1000000)"), [math.fsum(x)] * 50),
          "ventana mucho mayor que la tabla")
    check(iguales(valor(data, "sd(x, -1000000, 0)"),
                  [np.std(x[:i + 1]) for i in range(50)], atol=1e-14),
          "sd acumulada desde el principio")
    for expresion in ("mean(x, 60, 1000000)", "count(x, -90, -50)",
                      "shift(x, 99999999)"):
        check(np.isnan(valor(data, expresion)).all(), f"{expresion}: sin datos")
    check("demasiado grande" in error(data, "shift(x, 9999999999999)"),
          "desplazamiento descomunal")


def prueba_precision():
    n = 3000
    base = rng.randn(n)
    casos = {
        "valores grandes y variación pequeña": 1e9 + base,
        "un valor enorme aislado": np.where(np.arange(n) == 500, 1e16, base),
        "escalas muy distintas": base * 10. ** rng.randint(-9, 9, n),
    }
    for nombre, x in casos.items():
        data = tabla({"x": x})
        for funcion in ("sum", "mean", "sd"):
            exacta = np.array([
                _exacta(funcion, ventana(x, i, -24, 0)) for i in range(n)])
            calculada = valor(data, f"{funcion}(x, -24, 0)")
            escala = np.array([max(map(abs, ventana(x, i, -24, 0)))
                               for i in range(n)])
            tolerancia = 1e-9 * exacta if funcion == "sd" else 25 * 25 * 1.2e-16 * escala
            if funcion == "sd" and nombre.startswith("valores"):
                tolerancia = 1e-13 * escala
            check(np.all(np.abs(calculada - exacta) <= tolerancia + 1e-300),
                  f"precisión de {funcion}: {nombre}")
    constante = tabla({"x": np.full(500, 0.1)})
    check(np.all(valor(constante, "sd(x, -24, 0)") == 0),
          "la desviación de una serie constante es exactamente 0")


def _exacta(funcion, valores):
    from fractions import Fraction
    fracciones = [Fraction(v) for v in valores]
    suma = sum(fracciones)
    if funcion == "sum":
        return float(suma)
    media = suma / len(fracciones)
    if funcion == "mean":
        return float(media)
    return math.sqrt(sum((f - media) ** 2 for f in fracciones) / len(fracciones))


# ------------------------------------------------- operadores y funciones
def prueba_operadores():
    """Lo mismo que Python fila a fila; un error de Python es un dato que
    falta."""
    n = 400
    x, y = rng.randn(n) * 5, np.round(rng.randn(n) * 3)
    x[::17] = NAN
    data = tabla({"x": x, "y": y})
    expresiones = [
        "x + y * 2 - 1", "(x + y) * 2", "x / y", "x // y", "x % y", "-x ** 2",
        "2 ** -1", "x ** 2", "x ** 0.5", "-x", "+x", "--x", "x - -y",
        "2 * -x", "x ** 3 ** 2", "1 - 2 - 3", "8 / 4 / 2", "7 // 2 * 2 % 3",
        "abs(x)", "int(x)", "float(x)", "pow(x, 2)", "pow(2, y)", "round(x)",
        "round(x, 2)", "round(y * 0.05, 1)", "round(y * 1.005, 2)", "round(y * 5, -1)",
        "min(x, y)", "max(y, 0)", "max(y, 1, x)", "1e3 * x",
        ".5 * x", "abs(int(x)) + pow(y, 2) / 3", "(y > 1) * 5",
        "1 if y > 0 else 2", "y if y > 0 else 1 if y < -2 else 7",
        "0 < y < 3", "-3 <= y <= -1 < 5", "not y > 0", "y > 0 and y < 3",
        "y < 0 or y > 2", "not y", "y == 2", "y != 2", "sqrt(y)", "log(y)",
        "log(x, 2)", "exp(x)", "log10(y)", "sin(x) + cos(y)", "hypot(x, y)",
        "atan2(x, y)", "floor(x) + ceil(x)", "pi * e", "0.1 + 0.2", "3"]
    entorno = {k: getattr(math, k) for k in dir(math) if k[0] != "_"}
    for expresion in expresiones:
        esperado = []
        for a, b in zip(x.tolist(), y.tolist()):
            try:
                r = eval(expresion, {}, {**entorno, "x": a, "y": b})
                r = NAN if isinstance(r, complex) else float(r)
                # Python no sabe de datos que faltan: min(1, nan) es 1
                if "x" in expresion.replace("exp", "").replace("max", "") \
                        and math.isnan(a):
                    r = NAN
            except (ArithmeticError, ValueError):
                r = NAN
            esperado.append(r)
        check(iguales(valor(data, expresion), esperado, 1e-13), expresion)
    check(np.isnan(valor(data, "x > 0")[::17]).all(),
          "comparar un dato que falta da un dato que falta")
    # lo que dice la ayuda de los datos que faltan en and, or y **
    falta = tabla({"s": [1, 1], "n": [0, 0], "f": [NAN, NAN]})
    for expresion, esperado in {
            "s or f": 1, "n or f": NAN, "f or s": NAN, "n and f": 0,
            "s and f": NAN, "f and n": NAN, "f ** 0": 1, "1 ** f": 1,
            "f ** 2": NAN, "5 if s else f": 5, "f if s else 5": NAN,
            "5 if f else 5": NAN}.items():
        check(iguales(valor(falta, expresion), [esperado] * 2),
              f"datos que faltan: {expresion}")
    check(np.isnan(valor(data, "1e308 * 1e308 * y")).all(),
          "un desbordamiento no deja infinitos")


def prueba_sintaxis():
    data = tabla({"x": [1, 2, 3]})
    for expresion, motivo in {
            "": "falta la expresión", "x +": "incompleta", "(x": "paréntesis",
            "x)": "no se esperaba", "2x": "falta un operador",
            "x x": "falta un operador", "x = 2": "==", "x ^ 2": "**",
            "x \u2212 1": "guion normal", "x \u2013 1": "guion normal",
            "2 \u00d7 x": "multiplicar", "x[0]": "paréntesis",
            "noexiste + 1": "no existe la variable «noexiste»",
            "media(x, -1, 0)": "no existe la función «media»",
            "mean(x)": "mean(x, inf, sup)", "shift(x)": "shift(x, k)",
            "shift(x, 1.5)": "enteros", "shift(x, x)": "enteros",
            "sum(x, 0, -1)": "no puede ser mayor", "x if x > 1": "else",
            "'a' + x": "comillas", "x.real": "«.»", "\"x": "cerrar",
            "shiftBatch(x, 2) * 2": "toda la", "shiftBatch(x, 0)": "entre 1",
            "(" * 500 + "x" + ")" * 500: "anidada", "x" * 30000: "larga",
            "-" * 5000 + "x": "", "+".join(["x"] * 5000): "",
            "**".join(["x"] * 500): "anidada"}.items():
        obtenido = error(data, expresion)
        check(motivo in obtenido and bool(obtenido) == bool(motivo),
              f"{expresion[:30]!r}: se esperaba «{motivo}» y sale «{obtenido}»")


def prueba_expresiones_maliciosas():
    data = tabla({"x": [1, 2, 3]})
    rastro = os.path.join(tempfile.gettempdir(), f"gualbe_{os.getpid()}")
    for expresion in (
            "__import__('os').system('touch {0}')", "open('{0}', 'w')",
            "x + __import__('os').getpid()", "eval('1')", "exec('1')",
            "().__class__.__bases__[0].__subclasses__()", "lambda: 1",
            "[c for c in (1).__class__.__mro__]", "getattr(x, 'a')",
            "globals()", "x; import os", "x\nimport os", "{{'a': x}}['a']",
            "f'{{x}}'", "(x := 3)", "abs.__self__", "`__import__`('os')",
            "shift(__import__('os'), -1)", "float('1e5')", "str(x)"):
        expresion = expresion.format(rastro)
        check(error(data, expresion) != "", f"rechaza {expresion!r}")
        lista = tf.read_definitions(Table.from_list(
            Domain([], metas=[StringVariable("Variable"),
                              StringVariable("Expression")]),
            [["nueva", expresion]]))
        check(tf.build(lista, data.domain)[0][0].error,
              f"rechaza {expresion!r} desde una tabla")
    check(not os.path.exists(rastro), "ninguna expresión ha ejecutado código")
    # cuentas que colgarían Python al calcular enteros enormes
    _, tiempo = cronometro(lambda: valor(data, "9 ** 9 ** 9 ** 9"))
    check(tiempo < 1, "9 ** 9 ** 9 ** 9 no se cuelga")


# ------------------------------------------------------- fallos del original
def prueba_fallos_del_original():
    n = 12000
    x = np.arange(n, dtype=float)
    data = tabla({"x": x, "y": rng.randn(n)})
    for con, sin in (("shift(x, -1)", "shift(x,-1)"),
                     ("mean( x , -2 , 0 )", "mean(x,-2,0)")):
        check(iguales(valor(data, con), valor(data, sin), 0),
              f"los espacios no cambian {sin}")
    for funcion in ("sum", "mean", "min", "max"):
        check(iguales(valor(data, f"{funcion}(x,-1,-1)")[1:], x[:-1], 0),
              f"{funcion}(x,-1,-1) es x en t-1")
    check(list(np.flatnonzero(np.isnan(valor(data, "shift(x,1)")))) == [n - 1],
          "shift(x,1) solo falta en la última fila")

    nueva, _ = anade(data, {"a": "shift(x,1)", "b": "mean(x,0,2)",
                            "c": "shift(x,-1)", "d": "sd(y,-30,3)",
                            "e": "shift(d, -2) + c"})
    otra = data.transform(nueva.domain)
    check(iguales(otra.X, nueva.X, 1e-12, 1e-13),
          "aplicar el dominio por bloques da lo mismo que calcular")
    elegidas = np.array([0, 1, 4999, 5000, 5001, 9999, 10000, 11999])
    check(iguales(Table.from_table(nueva.domain, data, elegidas).X,
                  nueva.X[elegidas], 1e-12, 1e-13), "y solo en unas filas")
    muchas = rng.permutation(n)[:7000]
    check(iguales(Table.from_table(nueva.domain, data, muchas).X,
                  nueva.X[muchas], 1e-12, 1e-13), "y en muchas, desordenadas")

    entreno, prueba = tabla({"x": [1, 2, 3], "y": [0, 0, 0]}), \
        tabla({"x": [100, 101], "y": [0, 0]})
    con_retardo, _ = anade(entreno, {"r": "shift(x,-1)"})
    check(iguales(prueba.transform(con_retardo.domain).get_column("r"),
                  [NAN, 100], 0),
          "aplicar a otra tabla no arrastra filas de la anterior")
    check(iguales(con_retardo.get_column("r"), [NAN, 1, 2], 0)
          and iguales(entreno.transform(con_retardo.domain).get_column("r"),
                      [NAN, 1, 2], 0), "ni al revés")
    check("noexiste" in error(entreno, "x + noexiste"),
          "una variable inexistente es un error, no una columna vacía")
    check(iguales(valor(entreno, "log(x) + sqrt(x)"),
                  np.log([1, 2, 3]) + np.sqrt([1, 2, 3])), "log y sqrt")

    tabla_def = tf.definitions_table(entreno.domain, tf.build(
        [("r", "shift(x, -1)"), ("lote", "shiftBatch(y, 3)")],
        entreno.domain)[0])
    leidas = tf.read_definitions(tabla_def)
    check(leidas == [("x", ""), ("y", ""), ("r", "shift(x, -1)"),
                     ("lote_y_t-1", "shift(y,-1)"), ("lote_y_t-2", "shift(y,-2)"),
                     ("lote_y_t-3", "shift(y,-3)")],
          "la tabla de definiciones que sale se puede volver a leer")


def prueba_dominios_encadenados():
    """Un modelo aplicado a datos en bruto recalcula las variables a través de
    otras transformaciones, también por bloques."""
    from Orange.preprocess import Normalize
    n = 12000
    data = tabla({"x": rng.randn(n)})
    uno, _ = anade(data, {"a": "mean(x, -5, 5)"})
    dos, _ = anade(uno, {"b": "shift(a, 3)"})
    solo_b = Domain([dos.domain["b"]])
    check(iguales(data.transform(solo_b).X[:, 0], dos.get_column("b"), atol=1e-13),
          "dos constructores encadenados, desde los datos originales")
    normal = Normalize()(dos)
    check(iguales(data.transform(normal.domain).X, normal.X, 1e-9, 1e-12),
          "a través de otra transformación")
    fila = data[6000]
    check(iguales(float(Instance(solo_b, fila)[0]), dos[6000]["b"], atol=1e-13),
          "una sola fila de una tabla")


def prueba_alcance():
    """Desplazamientos anidados de signo contrario: la fila t depende de x en t,
    pero pasando por valores intermedios de otras filas."""
    expresiones = [
        "shift(shift(x, 7), -7)", "shift(shift(x, -3), 3)",
        "mean(shift(x, 7), -30, -7)", "mean(shift(x, -7), 1, 7)",
        "shift(mean(x, -24, -1), 24)", "max(shift(x, -10), 5, 10)",
        "x - shift(shift(x, 1), -1)", "mean(sd(x, -5, 5), -3, 3)"]
    for n in (40, 2 * BLOQUE + 2000):
        data = tabla({"x": rng.randn(n)})
        nueva, _ = anade(data, {f"v{i}": e for i, e in enumerate(expresiones)})
        otra = data.transform(nueva.domain)
        for i, expresion in enumerate(expresiones):
            bien = nueva.get_column(f"v{i}")
            check(iguales(otra.get_column(f"v{i}"), bien, atol=1e-12),
                  f"al aplicar el dominio, {n} filas: {expresion}")
            filas = [0, 3, n // 2, n - 4, n - 1]
            variable = nueva.domain[f"v{i}"]
            check(iguales([variable.compute_value(data[f]) for f in filas],
                          bien[filas], atol=1e-12),
                  f"filas sueltas, {n} filas: {expresion}")
    nueva, _ = anade(data, {"futuro": "shift(x, 7)",
                            "previa": "mean(futuro, -30, -7)"})
    check(iguales(data.transform(nueva.domain).X, nueva.X, atol=1e-12),
          "lo mismo repartido en dos definiciones")


def prueba_detras_de_otros_widgets():
    """Variables que comparten cálculo (`SharedComputeValue`): Orange guarda lo
    de un bloque con la tabla entera como clave."""
    from Orange.preprocess import Impute, impute
    from Orange.projection import PCA
    from Orange.regression import LinearRegressionLearner, TreeLearner

    def datos(n, semilla):
        r = np.random.RandomState(semilla)
        X = r.randn(n, 3) * [1, 5, 9]
        return Table.from_numpy(
            Domain([ContinuousVariable(c) for c in "xyz"],
                   ContinuousVariable("o")), X, X @ [1, .2, .1] + r.randn(n))

    despues = {"m": "mean(PC1, -5, 0)", "s": "shift(PC2, 3) - PC1"}
    antes = {"a": "mean(x, -9, 0)", "b": "mean(y, -3, 3)"}
    for n in (BLOQUE, 2 * BLOQUE, 2 * BLOQUE + 2000):
        entreno, nuevos = datos(n, 1), datos(n, 2)

        # PCA -> Constructor -> modelo
        pca = PCA(n_components=2)(entreno)
        con, _ = anade(pca(entreno), despues)
        bien, _ = anade(pca(nuevos), despues)
        for dominio in (con.domain, Domain([con.domain["m"], con.domain["s"]])):
            calculada = nuevos.transform(dominio)
            for nombre in despues:
                check(iguales(calculada.get_column(nombre),
                              bien.get_column(nombre), 1e-9, 1e-9),
                      f"{nombre} detrás de una PCA, {n} filas")
        solo = Domain([con.domain["m"]], con.domain.class_var)
        modelo = LinearRegressionLearner()(con.transform(solo))
        check(iguales(modelo(nuevos), modelo(bien), 1e-9, 1e-9),
              f"predicciones detrás de una PCA, {n} filas")

        # Constructor -> PCA -> Constructor: dos niveles de derivadas. La
        # referencia va paso a paso, siempre con la tabla entera
        pca = PCA(n_components=2)(anade(entreno, antes)[0])
        con, _ = anade(pca(anade(entreno, antes)[0]), despues)
        bien, _ = anade(pca(anade(nuevos, antes)[0]), despues)
        calculada = nuevos.transform(con.domain)
        for nombre in ("PC1", "PC2", "m", "s"):
            check(iguales(calculada.get_column(nombre), bien.get_column(nombre),
                          1e-9, 1e-9),
                  f"Constructor, PCA, Constructor: {nombre}, {n} filas")

    # la imputación con un modelo solo le pasa las filas con huecos
    n = 2 * BLOQUE + 2000
    data = datos(n, 3)
    with data.unlocked():
        data.X[::7, 2] = NAN
    con, _ = anade(data, {"m": "mean(x, -5, 0)"})
    metodo = impute.Model(TreeLearner(max_depth=3))
    imputada = Impute(method=metodo)(con)
    check(iguales(data.transform(imputada.domain).X, imputada.X, 1e-9, 1e-9),
          "detrás de una imputación con modelo")


def prueba_filas_repetidas():
    """Con identificadores repetidos no siempre se sabe qué fila de la tabla es
    la que llega: o sale el valor correcto o un error, nunca otro valor."""
    from Orange.preprocess import Impute, impute
    from Orange.regression import SimpleTreeLearner

    def datos(n, semilla):
        r = np.random.RandomState(semilla)
        X = r.randn(n, 3)
        y = X @ [1, .5, -1]
        X[r.rand(n, 3) < .06] = NAN
        return Table.from_numpy(
            Domain([ContinuousVariable(c) for c in "xyz"],
                   ContinuousVariable("o")), X, y)

    vecinas = {"l": "shift(x, -1)", "m": "mean(y, -6, 0)", "lo": "shift(o, -1)"}
    sin_vecinas = {"d": "x * 2", "e": "y - d"}
    metodos = {"media": impute.Average(), "modelo": impute.Model(
        SimpleTreeLearner(min_instances=10, max_depth=10, seed=0))}
    for n in (500, 2 * BLOQUE + 300):
        nuevos = datos(n, 2)
        r = np.random.RandomState(3)
        tablas = {
            "normal": nuevos,
            "trozos que se solapan": Table.concatenate(
                (nuevos[:n * 3 // 5], nuevos[n * 2 // 5:])),
            "dos veces": Table.concatenate((nuevos, nuevos)),
            "muestra con reemplazo": nuevos[r.randint(0, n, n)]}
        for definiciones in (vecinas, sin_vecinas):
            entreno, _ = anade(datos(1000, 1), definiciones)
            for metodo, como in {"sin imputar": None, **metodos}.items():
                dominio = Impute(method=como)(entreno).domain if como \
                    else entreno.domain
                for nombre, data in tablas.items():
                    que = f"{nombre}, {n} filas, {metodo}, {list(definiciones)}"
                    bien = anade(data, definiciones)[0].transform(dominio)
                    try:
                        sale = data.transform(dominio)
                    except tf.RepeatedRowsError as ex:
                        # solo aquí puede haber duda, y tiene que decir qué hacer
                        check(nombre in ("dos veces", "muestra con reemplazo")
                              and metodo == "modelo" and definiciones is vecinas
                              and "Constructor" in str(ex)
                              and "repetidas" in str(ex), "error en " + que)
                    else:
                        check(iguales(sale.X, bien.X, 1e-9, 1e-9), que)

    # la búsqueda, frente a filas elegidas al azar
    r = np.random.RandomState(4)
    for vez in range(400):
        largo = r.randint(1, 12)
        bloque = tabla({"x": np.arange(largo)})
        bloque = bloque[r.randint(0, largo, largo)] if vez % 4 else bloque
        elegidas = np.flatnonzero(r.rand(largo) < r.rand())
        filas, de_quien = tf._rows_by_id(bloque[elegidas], bloque, {})
        if de_quien is None:
            check(np.array_equal(filas, elegidas), f"filas elegidas, {vez}")
        else:
            check(all(e in filas[de_quien == i] for i, e in enumerate(elegidas)),
                  f"la fila está entre las posibles, {vez}")
    otra = tabla({"x": np.arange(5)})
    check(tf._rows_by_id(otra, bloque, {}) is None, "filas de otra tabla")
    # al encadenar dos búsquedas
    filas, de_quien = tf._compose(
        np.array([0, 2, 2]), np.array([0, 0, 1]),
        np.array([7, 8, 3, 5, 6]), np.array([0, 0, 1, 2, 2]))
    check(filas.tolist() == [7, 8, 5, 6, 5, 6]
          and de_quien.tolist() == [0, 0, 0, 0, 1, 1], "filas posibles encadenadas")


def prueba_memoria_de_la_conversion():
    """Lo calculado para una tabla no se sirve a otra que ocupe su dirección,
    ni se queda al acabar."""
    data, _ = anade(tabla({"x": np.arange(6.)}), {"a": "x * 2"})
    variable, memoria = data.domain["a"], {}
    for valor_ in (1., 2., 3.):
        cruda = tabla({"x": np.full(4, valor_)})
        columna = tf._derived_columns(cruda, [variable], memoria)[variable]
        check(iguales(columna, [2 * valor_] * 4), "columna de su tabla")
        viva = weakref.ref(cruda)
        del cruda
        gc.collect()
        check(viva() is not None,
              "mientras se guarda la columna, la tabla sigue viva")
    check(len([k for k in memoria if isinstance(k, tuple)]) == 1,
          "solo se guarda lo de la última tabla")

    intermedias = []

    class PorPartes:
        """Como la imputación con un modelo: transforma tablas intermedias."""
        InheritEq = True

        def __call__(self, bloque):
            salida = np.zeros(len(bloque))
            for paso in range(3):
                parte = bloque[paso::3]
                intermedias.append(weakref.ref(parte))
                salida[paso::3] = parte.transform(
                    Domain([segunda.domain["b"]])).X[:, 0]
            return salida

    n = 4 * BLOQUE + 10
    cruda = tabla({"x": rng.randn(n)})
    primera, _ = anade(cruda, {"a": "mean(x, -3, 0)"})
    segunda, _ = anade(primera, {"b": "shift(a, 2) - a"})
    dominio = Domain([ContinuousVariable("q", compute_value=PorPartes())])
    check(iguales(cruda.transform(dominio).X[:, 0], segunda.get_column("b"),
                  atol=1e-12), "cada bloque, con sus columnas")
    gc.collect()
    check(not any(t() is not None for t in intermedias)
          and not len(getattr(tf._local, "memories", ())),
          "al acabar no queda nada en memoria")


def prueba_sin_interioridades_de_orange():
    """Sin la clase de Orange en la que se busca la tabla completa, los widgets
    cargan y calculan con lo que reciban."""
    codigo = """
import sys; sys.path.insert(0, sys.argv[1])
import Orange.data.table as T
conversion = T._ArrayConversion
del T._ArrayConversion
import comun, numpy as np
from Orange.data import ContinuousVariable, Domain, Table
from orangecontrib.orange_gualbe_ts import timefeatures as tf
from orangecontrib.orange_gualbe_ts.widgets import owtimefeatures, owdependencygraph
T._ArrayConversion = conversion
t = Table.from_numpy(Domain([ContinuousVariable("x")]), np.arange(9.)[:, None])
d, o = tf.build([("a", "shift(x, -1)")], t.domain)
r, _ = tf.add_features(t, d, o)
assert np.array_equal(t.transform(r.domain).X, r.X, equal_nan=True)
"""
    proceso = subprocess.run(
        [sys.executable, "-c", codigo, os.path.join(REPO, "tests")],
        capture_output=True, text=True)
    check(proceso.returncode == 0, "sin _ArrayConversion: " + proceso.stderr[-300:])


def prueba_coste_del_analisis():
    data = tabla({"x": rng.randn(10)})
    anidada = "x"
    for _ in range(18):
        anidada = f"1<({anidada})<3"
    tracemalloc.start()
    (_, defs), tiempo = cronometro(lambda: anade(data, {"a": anidada}))
    pico = tracemalloc.get_traced_memory()[1] / 2 ** 20
    tracemalloc.stop()
    check(defs["a"].error is None and tiempo < 1 and pico < 10,
          f"18 comparaciones encadenadas y anidadas: {tiempo:.2f} s, {pico:.0f} MB")
    x = data.get_column("x")
    check(iguales(valor(data, "-1 < x < 0.5 < 2 > x"), (-1 < x) & (x < .5)),
          "comparaciones encadenadas")
    # una lista larguísima que cuelga de un ciclo
    ciclo = {"a": "b", "b": "a", "v0": "a"}
    ciclo.update({f"v{i}": f"v{i - 1} + 1" for i in range(1, 10000)})
    (lista, orden), tiempo = cronometro(
        lambda: tf.build(list(ciclo.items())[::-1], data.domain))
    check(not orden and all(d.error for d in lista) and tiempo < 3,
          f"10 000 definiciones detrás de un ciclo: {tiempo:.1f} s")
    errores = {d.name: d.error for d in lista}
    check("→" in errores["a"] and "→" in errores["b"]
          and "depende de «a»" in errores["v0"]
          and "depende de «v7»" in errores["v8"], "y cada una con su motivo")


# --------------------------------------------------- nombres y dependencias
def prueba_nombres():
    data = tabla({"PM2.5": [1, 2, 3], "con espacio": [4, 5, 6],
                  "sum": [7, 8, 9], "2m": [1, 1, 1], "año": [2, 2, 2],
                  "a.b": [1, 2, 3], "a b": [10, 20, 30], "if": [5, 5, 5],
                  "ALJARAFE-O3-AT_IN": [3, 3, 3]})
    for expresion, esperado in {
            "PM2_5 * 2": [2, 4, 6], "`PM2.5` * 2": [2, 4, 6],
            "con_espacio": [4, 5, 6], "`con espacio`": [4, 5, 6],
            "sum": [7, 8, 9], "sum(sum, -1, 0)": [7, 15, 17],
            "_2m + año": [3, 3, 3], "`a b` + `a.b`": [11, 22, 33],
            "`if`": [5, 5, 5], "ALJARAFE_O3_AT_IN": [3, 3, 3]}.items():
        check(iguales(valor(data, expresion), esperado), expresion)
    check("acentos" in error(data, "a_b"), "nombre ambiguo")
    resultado, _ = anade(tabla({"x": [1, 2], "e": [5, 6]}), {"n": "e + pi * 0"})
    check(iguales(resultado.get_column("n"), [5, 6]),
          "una variable llamada «e» manda sobre la constante")


def prueba_dependencias():
    data = tabla({"x": [1, 2, 3, 4, 5, 6]})
    resultado, defs = anade(data, {
        "c": "shift(b, -1)", "b": "a + 1", "a": "x * 2", "mal": "x +",
        "peor": "mal * 2", "y": "z", "z": "shift(y, -1)", "de_ciclo": "z + 1",
        "yo": "yo + 1", "x": "x * 3", "a ": "x", "bien": "mean(c, -1, 0)"})
    check([v.name for v in resultado.domain.attributes]
          == ["x", "c", "b", "a", "bien"], "columnas en el orden de la lista")
    check(iguales(resultado.get_column("c"), [NAN, 3, 5, 7, 9, 11]),
          "cada variable puede usar otras que van detrás")
    check(iguales(resultado.get_column("bien"), [NAN, 3, 4, 6, 8, 10]),
          "y varias seguidas")
    for nombre, motivo in {"mal": "incompleta", "peor": "depende de «mal»",
                           "y": "y → z → y", "z": "y → z → y",
                           "de_ciclo": "depende de «z»", "yo": "yo → yo"}.items():
        check(motivo in (defs[nombre].error or ""), f"error de {nombre}")
    lista, _ = tf.build([("x", "1"), ("n", "1"), ("n", "2"), ("", "x")],
                        data.domain)
    check("datos" in lista[0].error and lista[1].error is None
          and "repetido" in lista[2].error and "falta el nombre" in lista[3].error,
          "nombres repetidos o vacíos")
    anidada = valor(data, "shift(mean(x * 2, -1, 0), -1)")
    check(iguales(anidada, [NAN, 2, 3, 5, 7, 9]), "ventanas anidadas")

    cadena = {"v0": "x"}
    cadena.update({f"v{i}": f"v{i - 1} + v{i - 1}" for i in range(1, 60)})
    (larga, _), tiempo = cronometro(lambda: anade(data, cadena))
    check(tiempo < 1 and larga.X[0, -1] == 2. ** 59,
          "una cadena de dependencias no se dispara")
    check(iguales(data.transform(Domain([larga.domain["v59"]])).X[0], [2. ** 59]),
          "ni al recalcularla en otra tabla")


# ------------------------------------------------------------ tipos y tablas
def prueba_tipos():
    dominio = Domain(
        [TimeVariable("t", have_date=1), ContinuousVariable("x", 1),
         DiscreteVariable("nivel", values=("10", "20")),
         DiscreteVariable("turno", values=("mañana", "tarde"))],
        DiscreteVariable("clase", values=("no", "sí")),
        [StringVariable("nota"), ContinuousVariable("m")])
    data = Table.from_list(dominio, [
        [0, 1, "10", "mañana", "no", "a", 5], [86400, 2, "20", "tarde", "sí", "", 6],
        [172800, None, None, None, None, "b", 7]])
    data.name, data.attributes["clave"] = "mis datos", 1
    with data.unlocked():
        data.set_weights(2)
    lista, orden = tf.build(
        [("a", "nivel * 2"), ("b", "turno == 'tarde'"), ("c", "nota != 'a'"),
         ("d", "count(nota, -1, 0)"), ("e", "m - x", True), ("f", "t / 86400"),
         ("g", "turno + 1"), ("h", "shift(x, -1)"), ("i", "clase == 'sí'")],
        dominio)
    r, _ = tf.add_features(data, lista, orden)
    for nombre, esperado in {"a": [20, 40, NAN], "b": [0, 1, NAN],
                             "c": [0, NAN, 1], "d": [1, 1, 1], "e": [4, 4, NAN],
                             "f": [0, 1, 2], "h": [NAN, 1, 2],
                             "i": [0, 1, NAN]}.items():
        check(iguales(np.asarray(r.get_column(nombre), dtype=float), esperado),
              f"tipos: {nombre}")
    check("no es numérica" in lista[6].error, "categórica en una cuenta")
    check(r.domain.class_vars == dominio.class_vars
          and r.domain.metas[:2] == dominio.metas
          and r.domain.metas[2].name == "e", "conserva clase y metas")
    check(r.name == "mis datos" and r.attributes == {"clave": 1}
          and np.array_equal(r.ids, data.ids) and np.array_equal(r.W, data.W)
          and iguales(r.Y, data.Y), "conserva nombre, atributos, filas y pesos")
    check(r.domain["h"].number_of_decimals == 1, "decimales de un retardo")
    check(list(r[:, "nota"].metas.ravel()) == ["a", "", "b"], "metas de texto")

    solo_metas = Table.from_numpy(
        Domain([], metas=[ContinuousVariable("m")]), np.empty((3, 0)),
        metas=np.array([[1.], [2.], [3.]]))
    r, _ = anade(solo_metas, {"n": "shift(m, -1)"})
    check(iguales(r.X[:, 0], [NAN, 1, 2]), "variables en las metas")

    dispersa = tabla({"x": [1, 0, 3], "y": [0, 0, 1]}).to_sparse()
    r, _ = anade(dispersa, {"n": "shift(x, -1) + y"})
    check(iguales(r.get_column("n"), [NAN, 1, 1]), "matriz dispersa")

    # en otra tabla, una categórica numérica puede traer otros valores
    r, _ = anade(data, {"a": "nivel * 2", "b": "turno == 'tarde'"})
    for valores, esperado in (((("5", "alto")), [10, NAN, NAN]),
                              ((), [NAN, NAN, NAN])):
        otra = Table.from_numpy(
            Domain([DiscreteVariable("nivel", values=valores),
                    DiscreteVariable("turno", values=("1", "2"))]),
            np.array([[0, 0], [1, 1], [NAN, NAN]]) if valores
            else np.array([[NAN, 0], [NAN, 1], [NAN, NAN]]))
        calculada = otra.transform(r.domain)
        check(iguales(np.asarray(calculada.get_column("a"), float), esperado),
              f"categórica numérica con valores {valores}")
        check(iguales(calculada.get_column("b"), [0, 0, NAN]),
              "categórica de texto con valores numéricos")

    antes = data.X.copy(), data.metas.copy()
    check(iguales(antes[0], data.X) and (antes[1] == data.metas).any(),
          "no modifica los datos de entrada")
    igual, _ = tf.add_features(data, [], [])
    check(igual is data, "sin definiciones sale la misma tabla, sin copiar")


def prueba_series():
    n = 30
    dominio = Domain([TimeVariable("t", have_date=1), ContinuousVariable("x")],
                     ContinuousVariable("y"))
    serie = Timeseries.from_numpy(
        dominio, np.c_[np.arange(n) * 86400., rng.randn(n)], rng.randn(n),
        time_attr=dominio["t"])
    serie.set_interpolation("cubic", True)
    r, _ = anade(serie, {"a": "shift(x, -1)"})
    check(isinstance(r, Timeseries) and r.time_variable is r.domain["t"]
          and r.time_delta is serie.time_delta, "una serie sigue siendo una serie")
    check(r._interp_method == "cubic" and r._interp_multivariate,
          "y conserva la interpolación")
    secuencial = Timeseries.from_numpy(Domain([ContinuousVariable("x")]),
                                       rng.randn(n, 1))
    r, _ = anade(secuencial, {"a": "shift(x, -1)"})
    check(isinstance(r, Timeseries) and r.time_variable is None,
          "serie sin variable temporal")


def prueba_variables():
    data = tabla({"x": rng.randn(20), "y": rng.randn(20)})
    r, _ = anade(data, {"a": "x + 1", "b": "mean(a, -2, 0) * y"})
    otra, _ = anade(data, {"a": "x + 1", "b": "mean(a, -2, 0) * y"})
    distinta, _ = anade(data, {"a": "x + 2", "b": "mean(a, -2, 0) * y"})
    b = r.domain["b"]
    check(b == otra.domain["b"] and hash(b) == hash(otra.domain["b"]),
          "dos variables con la misma definición son iguales")
    check(b != distinta.domain["b"], "si cambia una de la que depende, no")
    copia = pickle.loads(pickle.dumps(r.domain))
    check(copia == r.domain and iguales(data.transform(copia).X, r.X, atol=1e-14),
          "se puede guardar y cargar")
    check(len(pickle.dumps(r.domain)) < 5000, "sin datos dentro")

    segunda, orden = tf.build([("a", "x + 1"), ("c", "a * 2"), ("b", "x")], r.domain)
    check(segunda[0].present and [d.name for d in orden] == ["c"]
          and "repetido" in segunda[2].error,
          "una definición ya calculada en los datos no es un error")
    nueva, _ = tf.add_features(r, segunda, orden)
    check([v.name for v in nueva.domain.attributes] == ["x", "y", "a", "b", "c"],
          "ni se repite su columna")
    check(("a", "x + 1") in tf.read_definitions(
        tf.definitions_table(r.domain, [])),
        "la tabla recoge las definiciones de un constructor anterior")


def prueba_tabla_de_definiciones():
    with tempfile.TemporaryDirectory() as carpeta:
        for nombre, separador in (("d.csv", ","), ("d.tab", "\t")):
            ruta = os.path.join(carpeta, nombre)
            with open(ruta, "w", encoding="utf-8") as f:
                for fila in (("Variable", "Expression"), ("x", "nan"), ("y", ""),
                             ("a", '"shift(x, -1)"'), ("b", '"mean(a, -2, 0)"'),
                             ("c", "5")):
                    f.write(separador.join(fila) + "\n")
            leidas = tf.read_definitions(Table.from_file(ruta))
            check(leidas == [("x", ""), ("y", ""), ("a", "shift(x, -1)"),
                             ("b", "mean(a, -2, 0)"), ("c", "5")],
                  f"lee {nombre}: {leidas}")
    original = Table.from_list(
        Domain([DiscreteVariable("Variable", values=("x", "a"))],
               metas=[StringVariable("Expression")]),
        [["x", "nan"], ["a", "shift(x,-1)"]])
    check(tf.read_definitions(original) == [("x", ""), ("a", "shift(x,-1)")],
          "lee la tabla del add-on original")
    data = tabla({"x": [1, 2]})
    lista, _ = tf.build([("a", "x"), ("m", "x * 2", True)], data.domain)
    con_meta = tf.definitions_table(data.domain, lista)
    check(tf.read_metas(con_meta) == {"m"} and tf.read_definitions(con_meta)
          == [("x", ""), ("a", "x"), ("m", "x * 2")],
          "la tabla dice qué variables son metas")
    r, _ = tf.add_features(data, *tf.build([("m", "x * 2", True)], data.domain))
    check(tf.read_metas(tf.definitions_table(r.domain, [])) == {"m"},
          "también las de un constructor anterior")
    sin_metas = tf.definitions_table(data.domain, lista[:1])
    check(len(sin_metas.domain.metas) == 2 and not tf.read_metas(sin_metas),
          "sin metas, solo las dos columnas")
    try:
        tf.read_definitions(tabla({"Variable": [1]}))
        check(False, "una tabla sin la columna Expression tiene que fallar")
    except ValueError as ex:
        check("Expression" in str(ex), "y dice qué falta")


def prueba_aviso_de_vacias():
    data = tabla({"x": [1, 2, 3], "v": [NAN] * 3})
    lista, orden = tf.build([("a", "shift(x, -3)"), ("b", "log(-x)"),
                             ("c", "v + 1"), ("d", "shift(x, -2)")], data.domain)
    _, vacias = tf.add_features(data, lista, orden)
    check([d.name for d in vacias] == ["a", "b", "c"], "detecta columnas vacías")
    check("3 filas" in tf.why_empty(vacias[0], 3)
          and "negativo" in tf.why_empty(vacias[1], 3), "y explica por qué")
    check("1 fila" in tf.why_empty(vacias[0], 1)
          and "1 filas" not in tf.why_empty(vacias[0], 1), "en singular")


# --------------------------------------------------------------- rendimiento
def prueba_rendimiento():
    """Márgenes amplios: solo detectan que el cálculo deje de ser vectorizado
    o dependa del tamaño de la ventana."""
    n = 50000
    data = tabla({c: rng.randn(n) for c in "xyzuv"})
    retardos = {f"{v}{k}": f"shift({v},-{k})" for v in "xyzuv" for k in range(1, 25)}
    (salida, _), tiempo = cronometro(lambda: anade(data, retardos))
    check(tiempo < 1, f"120 retardos en {tiempo:.2f} s")
    tracemalloc.start()
    anade(data, retardos)
    pico = tracemalloc.get_traced_memory()[1]
    tracemalloc.stop()
    check(pico < 1.5 * salida.X.nbytes,
          f"pico de memoria: {pico / salida.X.nbytes:.2f} veces la salida")
    for funcion in REFERENCIA:
        tiempos = [min(cronometro(lambda: valor(
            data, f"{funcion}(x, -{t}, 0)"))[1] for _ in range(3))
            for t in (24, 20000)]
        check(tiempos[1] < 4 * tiempos[0] + 0.02,
              f"{funcion}: {tiempos[0] * 1000:.1f} ms con 25 filas y "
              f"{tiempos[1] * 1000:.1f} ms con 20001")


for prueba in [v for k, v in list(globals().items()) if k.startswith("prueba_")]:
    print(prueba.__name__)
    prueba()
fin()
