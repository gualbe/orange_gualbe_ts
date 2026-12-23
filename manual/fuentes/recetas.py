# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Gualberto Asencio Cortés
# Part of orange_gualbe_ts. See the LICENSE and NOTICE files for details.
"""Recetario de expresiones del manual. Ejecutado con el Python de Orange,
comprueba que todas se calculan con los datos de los ejercicios."""

RECETAS = [
    ("Retardos y cambios", [
        ("Valor de ayer", "shift(Ventas, -1)"),
        ("Diferencia con ayer", "Ventas - shift(Ventas, -1)"),
        ("Cambio respecto a hace una semana, en %",
         "100 * (Ventas / shift(Ventas, -7) - 1)"),
        ("Los 14 retardos de golpe (14 variables)", "shiftBatch(Ventas, 14)")]),
    ("Medias y tendencia", [
        ("Media de la última semana, con hoy", "mean(Ventas, -6, 0)"),
        ("Media de la semana anterior, sin hoy", "mean(Ventas, -7, -1)"),
        ("Doble suavizado", "mean(mean(Ventas, -6, 0), -6, 0)"),
        ("¿Va al alza? Media corta sobre media larga",
         "1 if mean(Ventas, -6, 0) > mean(Ventas, -27, 0) else 0")]),
    ("Variabilidad y valores raros", [
        ("Desviación del último mes", "sd(Ventas, -27, 0)"),
        ("Rango de la semana", "max(Ventas, -6, 0) - min(Ventas, -6, 0)"),
        ("Valor tipificado con el mes anterior",
         "(Ventas - mean(Ventas, -28, -1)) / sd(Ventas, -28, -1)"),
        ("¿Es el máximo de los últimos 30 días?",
         "1 if Ventas == max(Ventas, -29, 0) else 0")]),
    ("Recuentos y categorías", [
        ("Gasto en publicidad de la semana", "sum(Publicidad, -6, 0)"),
        ("Días con publicidad en la semana",
         "sum(1 if Publicidad > 0 else 0, -6, 0)"),
        ("Categoría a número", '1 if Festivo == "sí" else 0'),
        ("Datos disponibles en la semana", "count(Ventas, -6, 0)")]),
    ("Miran al futuro (con cuidado)", [
        ("Valor de mañana, para usarlo como objetivo", "shift(Ventas, 1)"),
        ("Media centrada, para describir y no para predecir", "mean(Ventas, -3, 3)"),
        ("¿Es festivo mañana? El calendario se conoce",
         'shift(1 if Festivo == "sí" else 0, 1)')])]

if __name__ == "__main__":
    import os
    import sys
    sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "tests"))
    import comun
    import numpy as np
    from Orange.data import Table
    from orangecontrib.orange_gualbe_ts.timefeatures import add_features, build
    datos = Table(os.path.join(comun.REPO, "manual/ejercicios/heladeria.csv"))
    for _, grupo in RECETAS:
        for titulo, expresion in grupo:
            defs, orden = build([("nueva", expresion, False)], datos.domain)
            fallo = next((d.error for d in defs if d.error), None)
            comun.check(fallo is None, f"{expresion}: {fallo}")
            if fallo is None:
                r = add_features(datos, defs, orden, lambda: None, lambda _: None)
                r = r[0] if isinstance(r, tuple) else r
                v = r.get_column(defs[-1].name)
                comun.check(np.isfinite(v).sum() > 700, f"{expresion}: vacía")
                print(f"{expresion:62}", np.round(v[30:34], 2))
    comun.fin()
