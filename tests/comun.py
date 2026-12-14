# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Gualberto Asencio Cortés
# Part of orange_gualbe_ts. See the LICENSE and NOTICE files for details.

"""Lo común a los tests: se importa antes que nada de Orange.

- Usa el código de este repo, aunque la app tenga el add-on instalado.
- Trabaja sin pantalla y con los ajustes de los widgets en una carpeta
  temporal, para no leer ni escribir los del usuario.
- `check(condición, mensaje)` anota cada comprobación y `fin()` sale con 1 si
  alguna ha fallado.
"""
import atexit
import os
import shutil
import sys
import tempfile
import time
import warnings

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
warnings.simplefilter("ignore")

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, REPO)

import orangecontrib  # noqa: E402

orangecontrib.__path__ = [os.path.join(REPO, "orangecontrib")] + [
    p for p in orangecontrib.__path__ if not p.startswith(REPO)]

from orangewidget.settings import set_widget_settings_dir_components  # noqa: E402

_AJUSTES = tempfile.mkdtemp(prefix="orange_gualbe_ts_")
atexit.register(shutil.rmtree, _AJUSTES, ignore_errors=True)
set_widget_settings_dir_components(_AJUSTES, "aislado")

# Todas las versiones de Orange, con los mismos bloques: el fork de Orange-Gualbe
# los hace de hasta 100 000 filas y las fronteras quedarían sin probar
from Orange.data.table import _FromTableConversion  # noqa: E402

BLOQUE = _FromTableConversion.max_rows_at_once = 5000

import orangecontrib.orange_gualbe_ts as _paquete  # noqa: E402

assert os.path.abspath(_paquete.__file__).startswith(REPO + os.sep), \
    "se está probando una copia instalada"

_fallos = []
_total = 0


def check(condicion, mensaje):
    global _total
    _total += 1
    if not condicion:
        _fallos.append(mensaje)
        print("  FAIL " + mensaje)


def fin():
    print(f"{_total - len(_fallos)} de {_total} comprobaciones en verde")
    sys.stdout.flush()
    sys.exit(1 if _fallos else 0)


def cronometro(funcion):
    inicio = time.perf_counter()
    resultado = funcion()
    return resultado, time.perf_counter() - inicio
