# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Gualberto Asencio Cortés
# Part of orange_gualbe_ts. See the LICENSE and NOTICE files for details.

import sys

import numpy as np
from scipy.stats import norm

from Orange.data import ContinuousVariable, Domain, Table
from Orange.data.util import get_unique_names
from orangecontrib.timeseries.models import _BaseModel

try:
    from orangecontrib.timeseries import functions as _timeseries_functions
    _MODEL_EVALUATION = _timeseries_functions.model_evaluation.__code__
except (ImportError, AttributeError):
    _MODEL_EVALUATION = None    # ver _raw_values


def fill_forward(values):
    """Cada hueco, con el último valor anterior que no falta. Los del
    principio, sin anterior, siguen faltando. Nunca usa valores posteriores."""
    values = np.asarray(values, dtype=float)
    if values.ndim == 2:
        return np.column_stack([fill_forward(c) for c in values.T]) \
            if values.shape[1] else values.copy()
    known = ~np.isnan(values)
    last = np.maximum.accumulate(np.where(known, np.arange(len(values)), -1))
    return np.where(last >= 0, values[np.maximum(last, 0)], np.nan)


def _raw_values(table):
    """(y, X) de `table` sin interpolar, si llega de `model_evaluation` de
    Orange3-Timeseries; None en otro caso.

    `model_evaluation` interpola toda la serie antes de ajustar cada modelo, y
    la interpolación rellena un hueco con el valor siguiente: el retardo de una
    fila llevaría dentro el valor que se quiere predecir. No hay otra forma de
    llegar a la serie original que buscarla en la llamada en curso. Si no se
    encuentra, o no encaja fila a fila con la interpolada, se usa lo que llega.
    """
    frame = sys._getframe(1) if _MODEL_EVALUATION is not None else None
    while frame is not None and frame.f_code is not _MODEL_EVALUATION:
        frame = frame.f_back
    if frame is None:
        return None
    raw = frame.f_locals.get("data")
    interpolated = frame.f_locals.get("interp_data")
    if not isinstance(raw, Table) or not isinstance(interpolated, Table):
        return None
    # la interpolada sale ordenada por tiempo y sin las filas sin tiempo
    rows = np.arange(len(raw))
    time = getattr(interpolated, "time_variable", None)
    if time is not None and time.name in raw.domain:
        values = raw.get_column(time.name)
        rows = rows[~np.isnan(values)]
        rows = rows[np.argsort(values[rows])]
    if len(rows) != len(interpolated) or raw.domain != interpolated.domain:
        return None
    X = raw.X[rows]
    Y = np.asarray(raw.Y, dtype=float).reshape(len(raw), -1)[rows]
    for original, filled in ((X, interpolated.X),
                             (Y, np.asarray(interpolated.Y).reshape(Y.shape))):
        known = ~np.isnan(original)
        if not np.array_equal(original[known], filled[known]):
            return None
    places = np.searchsorted(interpolated.ids, table.ids)
    if np.any(places >= len(interpolated)) \
            or not np.array_equal(interpolated.ids[places], table.ids):
        return None
    return Y[places, 0], X[places]


class _Results:
    """Contenedor mínimo compatible con lo que `_BaseModel.residuals()`
    espera encontrar en `self.results` (solo el atributo `resid`). AIC/BIC
    no tienen una definición general para un learner de regresión
    arbitrario, así que deliberadamente no se rellenan: quien los use
    (p. ej. el widget "Model Evaluation") verá un valor de error en vez de
    un número inventado."""

    def __init__(self, resid):
        self.resid = resid


class RegressionForecaster(_BaseModel):
    """Autorregresión (AR) genérica sobre un ``Orange.base.Learner`` de
    regresión arbitrario (kNN, Árbol, Regresión Lineal, Bosque Aleatorio,
    ...), en vez de un método de ajuste fijo como usan ARIMA (mínimos
    cuadrados/máxima verosimilitud) o VAR.

    Cada valor de la serie se predice a partir de sus propios `ar_order`
    valores anteriores (lags) y, opcionalmente (si `exog_ar_order > 0`),
    también de los `exog_ar_order` valores anteriores de las demás
    variables de la tabla de entrada (todas menos la temporal y la
    variable objetivo): se construye una tabla de entrenamiento con esos
    lags como atributos y se entrena el learner recibido igual que haría
    el widget "Predictions" de Orange.

    El pronóstico a varios pasos es recursivo: se predice un paso, se añade
    el valor predicho al historial como si fuera dato real, y se repite
    hasta completar los pasos pedidos — igual que hacen ARIMA/VAR. Para
    las variables exógenas (de las que no hay forma de conocer valores
    futuros reales) se asume que cada una mantiene su último valor
    observado a partir del final de los datos de entrada ("carry
    forward"): sus lags siguen siendo los valores reales mientras estén
    disponibles, y pasan a repetir el último valor real en cuanto el
    horizonte de predicción los sobrepasa.

    El intervalo de confianza es una aproximación genérica: al contrario
    que ARIMA/VAR, un learner de regresión arbitrario no tiene una fórmula
    cerrada para la incertidumbre de la predicción, así que se usa la
    desviación típica de los residuos dentro de muestra, ensanchada con la
    raíz cuadrada del horizonte (mismo crecimiento que un paseo aleatorio).
    """

    def __init__(self, regression_learner, ar_order=3, exog_ar_order=0):
        super().__init__()
        self.regression_learner = regression_learner
        self.ar_order = ar_order
        self.exog_ar_order = exog_ar_order
        # Conservador: aun sin saber si los datos traeran variables
        # exogenas, `max_order` (usado por Model Evaluation para calcular
        # cuantas filas hacen falta) debe reflejar el peor caso.
        self.order = (max(ar_order, exog_ar_order),)
        self._domain = None
        self._fitted_insample = None
        self._resid_std = 0.0
        self._last_window = None
        self._exog_vars = []
        self._last_exog_windows = []

    def __str__(self):
        name = getattr(self.regression_learner, 'name', None) \
            or str(self.regression_learner)
        extra = ', AR exog={}'.format(self.exog_ar_order) \
            if self.exog_ar_order else ''
        return 'Regresión ({}, AR={}{})'.format(name, self.ar_order, extra)

    def fit(self, endog, exog=None):
        time_var = None
        self._unscorable = False
        if isinstance(endog, Table):
            assert exog is None
            y, X_full = self._orange_arrays(endog)
            raw = _raw_values(endog)
            if raw is not None:
                y, X_full = raw[0][:len(y)], raw[1][:len(y)]
                # sus valores ajustados no se pueden puntuar: ver fittedvalues
                self._unscorable = bool(np.isnan(y).any())
            attrs = list(endog.domain.attributes)
            time_var = getattr(endog, 'time_variable', None)
            # por igualdad: tras Data Sampler, la variable temporal de la
            # serie es igual a la del dominio, pero no el mismo objeto
            exog_idx = [i for i, v in enumerate(attrs) if v != time_var]
            self._exog_vars = [attrs[i] for i in exog_idx]
            X_exog = X_full[:, exog_idx] if exog_idx else \
                np.zeros((len(y), 0))
        else:
            y = np.asarray(endog, dtype=float)
            X_exog = np.zeros((len(y), 0))
            self._exog_vars = []

        y = np.asarray(y, dtype=float)
        p = self.ar_order
        q = self.exog_ar_order
        m = len(self._exog_vars)
        use_exog = m > 0 and q > 0
        n = len(y)
        start = max(p, q) if use_exog else p
        if n <= start:
            raise ValueError(
                'La serie tiene {} valor(es); hacen falta más de {} '
                '(el mayor de los órdenes autorregresivos elegidos) para '
                'entrenar.'.format(n, start))

        self._endog = y
        # Los huecos de los retardos se rellenan solo con valores anteriores:
        # el valor de la fila t nunca puede depender de y(t) ni de lo
        # posterior. Las filas sin objetivo no entrenan.
        filled = fill_forward(y)
        X_exog = fill_forward(X_exog)

        used_names = ['lag{}'.format(k) for k in range(1, p + 1)]
        lag_vars = [ContinuousVariable(name) for name in used_names]
        target_lag_cols = [filled[start - k:n - k] for k in range(1, p + 1)]

        exog_lag_vars = []
        exog_lag_cols = []
        if use_exog:
            for j, var in enumerate(self._exog_vars):
                col = X_exog[:, j]
                for k in range(1, q + 1):
                    name = get_unique_names(
                        used_names, '{}_t-{}'.format(var.name, k))
                    used_names.append(name)
                    exog_lag_vars.append(ContinuousVariable(name))
                    exog_lag_cols.append(col[start - k:n - k])

        target_var = ContinuousVariable('target')
        domain = Domain(lag_vars + exog_lag_vars, target_var)
        X = np.column_stack(target_lag_cols + exog_lag_cols)
        target = y[start:]
        complete = ~np.isnan(X).any(axis=1)
        learn = complete & ~np.isnan(target)
        if not learn.any():
            raise ValueError(
                'No hay ninguna fila con el valor de la serie y todos sus '
                'retardos: faltan demasiados datos.')
        fitted_model = self.regression_learner(
            Table.from_numpy(domain, X[learn], target[learn]))

        self.model = fitted_model
        self._domain = domain
        self._fitted_insample = np.full(len(target), np.nan)
        self._fitted_insample[complete] = np.asarray(fitted_model(
            Table.from_numpy(domain, X[complete], target[complete])),
            dtype=float)
        resid = target - self._fitted_insample
        self.results = _Results(resid=resid)
        known = resid[~np.isnan(resid)]
        self._resid_std = (
            float(np.std(known, ddof=1)) if len(known) > 1 else 0.0)
        self._last_window = filled[-p:].tolist()
        self._last_exog_windows = (
            [X_exog[-q:, j].tolist() for j in range(m)] if use_exog else [])
        return self

    def _fittedvalues(self):
        return self._fitted_insample

    def fittedvalues(self, as_table=False):
        # Los valores ajustados empiezan tras los primeros retardos, y
        # model_evaluation solo sabe puntuar uno más corto que la serie si al
        # objetivo no le faltan valores: si no, se detiene con un IndexError.
        # Mejor que la fila «in-sample» de este modelo salga como «err».
        if getattr(self, "_unscorable", False):
            raise ValueError(
                'Con huecos en la serie, Model Evaluation no puede puntuar '
                'los valores ajustados de este modelo.')
        return super().fittedvalues(as_table)

    def _predict(self, steps, exog, alpha):
        p = self.ar_order
        q = self.exog_ar_order
        use_exog = bool(self._last_exog_windows) and q > 0
        window = list(self._last_window)
        exog_windows = [list(w) for w in self._last_exog_windows]

        forecasts = []
        for _ in range(steps):
            # Lags mas recientes primero: [y_{t-1}, y_{t-2}, ..., y_{t-p}],
            # mismo orden de columnas que en el entrenamiento.
            feats = window[-1:-p - 1:-1]
            if use_exog:
                for ew in exog_windows:
                    feats = feats + ew[-1:-q - 1:-1]
            feats = np.array(feats, dtype=float).reshape(1, -1)
            row_table = Table.from_numpy(
                self._domain, feats, np.full(1, np.nan))
            pred = float(np.asarray(self.model(row_table)).ravel()[0])
            forecasts.append(pred)
            window.append(pred)
            if use_exog:
                # No se conoce el valor futuro real de las variables
                # exogenas: se mantiene ("carry forward") el ultimo valor
                # conocido/asumido de cada una.
                for ew in exog_windows:
                    ew.append(ew[-1])

        forecast = np.asarray(forecasts)
        z = norm.ppf(1 - alpha / 2)
        horizon = np.arange(1, steps + 1)
        err = z * self._resid_std * np.sqrt(horizon)
        return np.asarray([forecast, forecast - err, forecast + err])
