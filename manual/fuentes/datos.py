# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Gualberto Asencio Cortés
# Part of orange_gualbe_ts. See the LICENSE and NOTICE files for details.
"""Datos de los ejercicios del manual. Son simulados, siempre los mismos.

Uso: python manual/fuentes/datos.py CARPETA"""
import os
import sys

import numpy as np
import pandas as pd

OUT = sys.argv[1]
os.makedirs(OUT, exist_ok=True)


def heladeria(semilla, base, por_grado, inicio, dias):
    """Ventas diarias: temperatura, fin de semana, festivos y una publicidad que
    hace efecto uno y dos días DESPUÉS de pagarla."""
    rng = np.random.default_rng(semilla)
    fechas = pd.date_range(inicio, periods=dias)
    dia = fechas.dayofyear.to_numpy()
    ruido = np.zeros(dias)
    for i in range(1, dias):
        ruido[i] = 0.75 * ruido[i - 1] + rng.normal(0, 1.7)
    temperatura = 19 - 9.5 * np.cos(2 * np.pi * (dia - 20) / 365.25) + ruido
    festivos = {"01-01", "01-06", "02-28", "05-01", "08-15", "10-12", "11-01",
                "12-06", "12-08", "12-25"}
    festivo = np.array([f.strftime("%m-%d") in festivos for f in fechas])
    campaña = rng.random(dias) < 0.22
    publicidad = np.where(campaña, rng.integers(4, 13, dias) * 10, 0)
    pub = np.concatenate([[0, 0], publicidad])
    semana = np.array([0, -4, -2, 3, 16, 38, 30])[fechas.dayofweek]
    ventas = (base + por_grado * temperatura + semana + 34 * festivo
              + 0.42 * pub[1:-1] + 0.20 * pub[:-2] + rng.normal(0, 6, dias))
    return pd.DataFrame({
        "Fecha": fechas.strftime("%Y-%m-%d"),
        "Temperatura": temperatura.round(1),
        "Publicidad": publicidad,
        "Festivo": np.where(festivo, "sí", "no"),
        "Ventas": np.maximum(ventas, 5).round(0).astype(int)})


heladeria(7, 60, 4.6, "2024-01-01", 731).to_csv(
    os.path.join(OUT, "heladeria.csv"), index=False)
heladeria(21, 85, 5.4, "2025-06-01", 214).to_csv(
    os.path.join(OUT, "heladeria_playa.csv"), index=False)

pd.DataFrame({
    "Fecha": pd.date_range("2026-03-02", periods=10).strftime("%Y-%m-%d"),
    "Ventas": [12, 15, 11, 18, 20, 17, None, 22, 19, 24]}).astype(
    {"Ventas": "Int64"}).to_csv(os.path.join(OUT, "mini.csv"), index=False)

rng = np.random.default_rng(3)
meses = pd.date_range("2012-01-01", periods=168, freq="MS")
i = np.arange(168)
perfil = np.array([.62, .66, .80, .95, 1.05, 1.22, 1.50, 1.58, 1.20, .98, .70, .74])
turistas = (210 + 1.35 * i) * perfil[i % 12] * np.exp(rng.normal(0, .035, 168))
turistas = pd.Series(turistas.round(1))
turistas[[40, 77, 78, 121]] = np.nan
pd.DataFrame({"Mes": meses.strftime("%Y-%m-%d"), "Turistas": turistas}).to_csv(
    os.path.join(OUT, "turistas.csv"), index=False)
print("datos en", OUT, os.listdir(OUT))
