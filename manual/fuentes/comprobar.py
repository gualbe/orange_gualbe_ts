# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Gualberto Asencio Cortés
# Part of orange_gualbe_ts. See the LICENSE and NOTICE files for details.
"""Abre los .ows como haría el lector: descomprime cada zip de docs/descargas en una
carpeta nueva. Comprueba que los resueltos dan las cifras del manual (los ejN.json de
ejercicios.py) y que los de ejemplo encuentran sus datos (sus cifras las comprueba
tests/test_ejemplos.py).

Uso: python manual/fuentes/comprobar.py CARPETA_DE_IMAGENES [1 2 3… ejemplos]"""
import glob
import json
import os
import sys
import tempfile
import zipfile

import lienzo
from lienzo import Flujo, comun, esperar, registro, tabla

import numpy as np
from AnyQt.QtCore import Qt
from AnyQt.QtWidgets import QPushButton
from Orange.evaluation import RMSE
from orangewidget.workflow.widgetsscheme import WidgetsScheme

IMG = sys.argv[1]
DESCARGAS = os.path.join(lienzo.REPO, "docs", "descargas")
TOLERANCIA = 0.02       # relativa: las versiones de las bibliotecas cambian


class Abierto(Flujo):
    def __init__(self, ruta):
        self.scheme = WidgetsScheme()
        self.scheme.set_runtime_env("basedir", os.path.dirname(ruta))
        self.scheme.widget_manager.set_creation_policy(
            self.scheme.widget_manager.Immediate)
        errores = []
        with open(ruta, "rb") as f:
            self.scheme.load_from(f, registry=registro, error_handler=errores.append)
        comun.check(not errores, f"{os.path.basename(ruta)}: {errores}")
        self.scheme.signal_manager.start()
        self.w = {}
        for i, nodo in enumerate(self.scheme.nodes):
            self.w[i] = self.scheme.widget_for_node(nodo)
        esperar(0.5)
        self.listo()
        for w in self.w.values():
            graves = [str(m) for m in w.Error.active] if hasattr(w, "Error") else []
            comun.check(not graves, f"{w.name}: {graves}")

    def de(self, nombre, n=0):
        return [w for w in self.w.values() if w.name == nombre][n]


def iguales(que, a, b):
    a, b = np.array(a, float), np.array(b, float)
    ok = np.allclose(a, b, rtol=TOLERANCIA, atol=0.02)
    comun.check(ok, f"{que}: {np.round(a, 3)} y no {np.round(b, 3)}")
    print("  ", que, np.round(a, 3), "bien" if ok else "MAL")


def misma_tabla(que, a, b):
    comun.check(a == b, f"{que}: la tabla no coincide")
    print("  ", que, "tabla", "bien" if a == b else "MAL")


def evaluacion(f, esperado, pronostico):
    e = f.de("Model Evaluation")
    m = e.model         # sin pulsar «Apply»: al abrir el flujo se calcula solo
    comun.check(m.rowCount() > 0, "Model Evaluation no se ha calculado al abrir")
    filas = {m.headerData(i, Qt.Vertical): list(v) for i, v in enumerate(m)}
    for nombre, *cifras in esperado[1:]:
        if nombre in filas and "in-sample" not in nombre:
            iguales(nombre, [float(filas[nombre][0])], [cifras[0]])
            pronostico.append(nombre)


def comprueba(n, carpeta):
    fichero = f"ejercicio{n}.ows" if n < 9 else "ejercicio9_reto.ows"
    print(fichero)
    f = Abierto(os.path.join(carpeta, fichero))
    with open(os.path.join(IMG, f"ej{n}.json")) as c:
        cifras = json.load(c)
    if n in (2, 3):         # Lag/Lead no calcula hasta pulsar «Aplicar»
        lienzo.control(f.de("Variables Lag/Lead"), QPushButton, "Aplicar").click()
        f.listo()
    if n == 1:
        v = f.de("Line Chart").data.get_column("Ventas")
        iguales("ventas", [len(v), v.min(), v.max(), v.mean()],
                [cifras[k] for k in ("filas", "minimo", "maximo", "media")])
    elif n in (2, 4):
        misma_tabla("resultado", tabla(f.de("Data Table").input.table), cifras["tabla"])
    elif n == 3:
        t = f.de("Test and Score")
        esperar(0.2, lambda: all(x.results is not None for x in t.learners.values()),
                limite=30)
        for ranura in t.learners.values():
            r = getattr(ranura.results, "value", ranura.results)
            nombre = ranura.learner.name
            iguales(nombre, [RMSE(r)[0]], cifras["base"][nombre][:1])
    elif n == 5:
        a = f.de("Data Table").input.table.get_column("alerta")
        iguales("alertas", [(a == 1).sum()], [len(cifras["alertas"])])
    elif n == 6:
        p = f.de("Predictions")
        real, pred = p.data.get_column("Ventas"), p.predictors[0].results.predicted
        iguales("RMSE", [np.sqrt(np.mean((real - np.ravel(pred)) ** 2))],
                cifras["bien"][:1])
    elif n == 7:
        d = f.de("Data Table").input.table
        iguales("pronóstico", d.X[:, 0] if d.X.shape[1] else d.metas[:, 0].astype(float),
                [x[0] for x in cifras["t7"][1:]])
    else:
        vistos = []
        evaluacion(f, cifras["uno" if n == 8 else "evaluacion"], vistos)
        comun.check(len(vistos) == (6 if n == 8 else 3), f"modelos: {vistos}")


def ejemplo(ruta):
    print(os.path.basename(ruta))
    f = Abierto(ruta)
    ficheros = [w for w in f.w.values() if w.name == "File"]
    comun.check(ficheros, "no hay ningún File")
    for w in ficheros:
        leido = w.last_path()
        comun.check(w.data is not None and len(w.data) > 0, f"{leido}: sin datos")
        comun.check(os.path.samefile(os.path.dirname(leido), os.path.dirname(ruta)),
                    f"{leido} no es el del zip")
        print("  ", os.path.basename(leido), len(w.data), "filas")


def descomprime(nombre, carpeta):
    with zipfile.ZipFile(os.path.join(DESCARGAS, nombre)) as z:
        z.extractall(carpeta)
    (dentro,) = os.listdir(carpeta)     # cada zip trae todo en una carpeta
    return os.path.join(carpeta, dentro)


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as tmp:
        for que in sys.argv[2:] or [*range(1, 10), "ejemplos"]:
            if que == "ejemplos":
                nombres = [os.path.basename(r) for r in glob.glob(os.path.join(DESCARGAS, "[0-9]-*.zip"))]
                comun.check(len(nombres) == 5, f"ejemplos: {nombres}")
                for nombre in sorted(nombres):
                    carpeta = descomprime(nombre, os.path.join(tmp, nombre[:-4]))
                    ejemplo(os.path.join(carpeta, nombre[:-4] + ".ows"))
            else:
                nombre = f"ejercicio{que}" if int(que) < 9 else "ejercicio9_reto"
                comprueba(int(que), descomprime(nombre + ".zip", os.path.join(tmp, nombre)))
        # la carpeta completa: los mismos ficheros que los sueltos
        todo = descomprime("ejercicios.zip", os.path.join(tmp, "todo"))
        dentro = set(os.listdir(todo))
        comun.check(dentro == {f for f in os.listdir(lienzo.EJERCICIOS) if not f.startswith(".")},
                    f"ejercicios.zip: {dentro}")
    sys.stdout.flush()
    try:
        comun.fin()
    except SystemExit as fin:
        sys.stdout.flush()
        os._exit(fin.code or 0)
    os._exit(0)
