# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Gualberto Asencio Cortés
# Part of orange_gualbe_ts. See the LICENSE and NOTICE files for details.
"""Gráficos del manual (con las cifras de ejercicios.py) y esquemas del README e
iconos pasados a PNG.

Uso: python manual/fuentes/graficos.py CARPETA_DE_IMAGENES"""
import json
import os
import re
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402
from matplotlib.patches import FancyBboxPatch  # noqa: E402

IMG = sys.argv[1]
REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
TINTA, APAGADO, REJILLA = "#24292F", "#57606A", "#E3E7EB"
VERDE, NARANJA, GRIS = "#008F8C", "#C2701C", "#8A939C"
plt.rcParams.update({
    "font.family": ["Helvetica", "Arial"], "font.size": 9, "text.color": TINTA,
    "axes.edgecolor": REJILLA, "axes.labelcolor": APAGADO, "xtick.color": APAGADO,
    "ytick.color": TINTA, "axes.spines.top": False, "axes.spines.right": False,
    "savefig.dpi": 260, "axes.titlesize": 10, "axes.titleweight": "bold",
    "axes.titlelocation": "left"})


def lee(n):
    with open(os.path.join(IMG, f"ej{n}.json")) as f:
        return json.load(f)


def coma(x, d=1):
    return f"{x:.{d}f}".replace(".", ",")


def guarda(fig, nombre):
    fig.savefig(os.path.join(IMG, nombre + ".png"), bbox_inches="tight",
                pad_inches=0.08)
    plt.close(fig)


def comparacion():
    """RMSE de cada modelo a un día y a siete (ejercicio 8)."""
    d = lee(8)
    nombres = {"ARMA(1,0,0)": "ARIMA (1, 0, 0)", "VAR(7,n)": "VAR, 7 retardos"}
    fig, ejes = plt.subplots(1, 2, figsize=(6.9, 2.5), sharey=True, sharex=True)
    for eje, clave, titulo in ((ejes[0], "uno", "A 1 día vista"),
                               (ejes[1], "siete", "A 7 días vista")):
        filas = [f for f in d[clave][1:] if "in-sample" not in f[0]][::-1]
        eje.barh([nombres.get(f[0], f[0]) for f in filas], [f[1] for f in filas],
                 color=VERDE, height=0.52)
        for i, f in enumerate(filas):
            eje.text(f[1] + 0.6, i, coma(f[1]), va="center", fontsize=8.5)
        eje.set_title(titulo)
        eje.set_xlim(0, 36)
        eje.set_xlabel("RMSE (menos es mejor)")
        eje.tick_params(length=0)
        eje.grid(axis="x", color=REJILLA, lw=0.7)
        eje.set_axisbelow(True)
        eje.spines["bottom"].set_visible(False)
    fig.tight_layout(w_pad=2)
    guarda(fig, "g_comparacion")


def ordenes():
    """Pronóstico con 1 y con 7 retardos (ejercicio 7)."""
    d = lee(7)
    h = pd.read_csv(os.path.join(REPO, "manual/ejercicios/heladeria.csv"),
                    parse_dates=["Fecha"]).tail(28)
    futuro = pd.date_range(h.Fecha.iloc[-1], periods=15)
    fig, eje = plt.subplots(figsize=(6.9, 2.6))
    eje.plot(h.Fecha, h.Ventas, color=GRIS, lw=2)
    eje.text(h.Fecha.iloc[9], 236, "Ventas reales", color=TINTA, ha="center")
    for clave, color, texto in (("t7", VERDE, "T = 7: conserva\nel ritmo semanal"),
                                ("t1", NARANJA, "T = 1: se aplana\nhacia la media")):
        y = [h.Ventas.iloc[-1]] + [float(f[0]) for f in d[clave][1:]]
        eje.plot(futuro, y, color=color, lw=2)
        eje.plot(futuro[-1], y[-1], "o", color=color, ms=6)
        eje.text(futuro[-1] + pd.Timedelta(days=0.8), y[-1], texto, va="center")
    eje.axvline(h.Fecha.iloc[-1], color=APAGADO, lw=1, ls=(0, (4, 3)))
    eje.text(h.Fecha.iloc[-1] + pd.Timedelta(days=0.4), 78, "empieza el pronóstico",
             color=APAGADO, fontsize=8.5)
    eje.set_ylim(70, 250)
    eje.set_ylabel("Ventas")
    eje.grid(axis="y", color=REJILLA, lw=0.7)
    marcas = pd.date_range("2025-12-08", "2026-01-12", freq="7D")
    meses = {12: "dic", 1: "ene"}
    eje.set_xticks(marcas, [f"{m.day} {meses[m.month]}" for m in marcas])
    eje.tick_params(length=0)
    guarda(fig, "g_ordenes")


def evaluacion():
    """Repartir al azar frente a repartir por fechas."""
    azar = [0, 0, 1, 0, 0, 0, 1, 0, 1, 0, 0, 0, 1, 0, 0, 1, 0, 0]
    fechas = [0] * 13 + [1] * 5
    fig, eje = plt.subplots(figsize=(6.9, 1.75))
    for y, reparto, titulo, nota in (
            (1.55, azar, "Al azar", "El modelo entrena con días posteriores a los que "
             "predice: el resultado engaña."),
            (0, fechas, "Por fechas", "Entrena con el pasado y se prueba con el futuro, "
             "como en la realidad.")):
        for i, prueba in enumerate(reparto):
            eje.add_patch(FancyBboxPatch(
                (i + 0.06, y), 0.88, 0.62, boxstyle="round,pad=0,rounding_size=0.12",
                fc=NARANJA if prueba else VERDE, ec="none"))
        eje.text(-0.4, y + 0.31, titulo, ha="right", va="center", weight="bold")
        eje.text(0.06, y - 0.32, nota, color=APAGADO, fontsize=8.5, va="center")
    for x, color, texto in ((0.06, VERDE, "entrenamiento"), (4.3, NARANJA, "prueba")):
        eje.add_patch(FancyBboxPatch((x, 2.72), 0.4, 0.3, ec="none", fc=color,
                                     boxstyle="round,pad=0,rounding_size=0.08"))
        eje.text(x + 0.6, 2.87, texto, va="center", fontsize=8.5)
    eje.text(18, 2.87, "tiempo →", ha="right", va="center", color=APAGADO, fontsize=8.5)
    eje.set_xlim(-3, 18.1)
    eje.set_ylim(-0.6, 3.1)
    eje.axis("off")
    guarda(fig, "g_evaluacion")


def esquemas():
    """Los esquemas SVG del README, con WebKit (qlmanage, de macOS), y los iconos
    de los widgets, con Qt."""
    import subprocess
    import tempfile
    from PIL import Image, ImageChops
    with tempfile.TemporaryDirectory() as carpeta:
        nombres = ("flujo", "lag_lead", "ventanas", "prediccion")
        for n in nombres:
            # qlmanage recorta lo que no sea cuadrado y no conoce context-stroke
            with open(os.path.join(REPO, "assets", n + ".svg")) as f:
                svg = f.read()
            ancho = re.search(r'viewBox="0 0 ([\d.]+) ([\d.]+)"', svg)[1]
            raiz = svg[:svg.index(">") + 1]
            nueva = re.sub(r'viewBox="[^"]*"', f'viewBox="0 0 {ancho} {ancho}"', raiz)
            nueva = re.sub(r' (width|height)="[^"]*"', rf' \1="{ancho}"', nueva)
            with open(os.path.join(carpeta, n + ".svg"), "w") as f:
                f.write(nueva + re.sub(r"context-(stroke|fill)", "#3EA6A6",
                                       svg[len(raiz):]))
        subprocess.run(["qlmanage", "-t", "-s", "2000", "-o", carpeta, *(
            os.path.join(carpeta, n + ".svg") for n in nombres)],
            check=True, capture_output=True)
        for n in nombres:
            imagen = Image.open(os.path.join(carpeta, n + ".svg.png")).convert("RGB")
            fondo = Image.new("RGB", imagen.size, imagen.getpixel((0, 0)))
            zona = ImageChops.difference(imagen, fondo).getbbox()
            imagen.crop(zona).save(os.path.join(IMG, n + ".png"))

    from AnyQt.QtCore import QRectF, Qt
    from AnyQt.QtGui import QColor, QImage, QPainter
    from AnyQt.QtSvg import QSvgRenderer
    from AnyQt.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    iconos = os.path.join(REPO, "orangecontrib/orange_gualbe_ts/widgets/icons")
    for n in os.listdir(iconos):
        if n.startswith("ow") and n.endswith(".svg"):
            imagen = QImage(300, 300, QImage.Format_ARGB32)
            imagen.fill(Qt.transparent)
            p = QPainter(imagen)
            p.setRenderHint(QPainter.Antialiasing)
            p.setPen(Qt.NoPen)
            p.setBrush(QColor("#3EA6A6"))
            p.drawEllipse(4, 4, 292, 292)
            QSvgRenderer(os.path.join(iconos, n)).render(p, QRectF(54, 54, 192, 192))
            p.end()
            imagen.save(os.path.join(IMG, "icono_" + n[:-4] + ".png"))
    del app


if __name__ == "__main__":
    comparacion()
    ordenes()
    evaluacion()
    esquemas()
    print("gráficos en", IMG)
