# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Gualberto Asencio Cortés
# Part of orange_gualbe_ts. See the LICENSE and NOTICE files for details.
#
# The temporal functions and their semantics come from the Time Features
# Constructor widget of TimeFeatures-Orange, by Alejandro Rivas García and
# Francesc Rodríguez Díaz (GPL-3.0-or-later). The implementation is new.

"""Cálculo de variables temporales sobre tablas de Orange.

`build` analiza unas definiciones para un dominio y `add_features` añade las
columnas a una tabla. Cada variable nueva lleva en `compute_value` un
`TimeFeature`, que la recalcula si el dominio se aplica a otra tabla.

El coste de una ventana no depende de su tamaño. Sumas, medias y desviaciones
no restan sumas acumuladas: cada ventana es el final de un bloque más el
principio del siguiente (van Herk), así que solo intervienen sus propios
valores y no se pierde precisión con datos grandes.
"""
import sys

import numpy as np
import scipy.sparse as sp

from Orange.data import ContinuousVariable, Domain, Instance, RowInstance, \
    StringVariable, Table
from Orange.data.table import _ArrayConversion

from orangecontrib.timeseries import Timeseries

from orangecontrib.orange_gualbe_ts.expressions import (
    NUMBER, TEXT, Definition, Graph, Names, analyze, has_expression, parse)

#: filas que se procesan de una vez en las ventanas (acota la memoria)
SEGMENT = 1 << 16


# ------------------------------------------------------------------ ventanas
def shifted(x, offset):
    out = np.full(len(x), np.nan)
    n = len(x)
    if abs(offset) < n:
        if offset <= 0:
            out[-offset:] = x[:n + offset]
        else:
            out[:n - offset] = x[offset:]
    return out


def window(x, function, low, high, check=None):
    """`function` de x[t+low] … x[t+high], sin contar los valores que faltan ni
    las filas de fuera de la tabla; NaN si no queda ninguno."""
    n = len(x)
    out = np.full(n, np.nan)
    low, high = max(low, 1 - n), min(high, n - 1)
    if n == 0 or low > high:
        return out
    size = high - low + 1
    if function == "count":
        total = np.zeros(n + 1, dtype=np.int64)
        np.cumsum(~np.isnan(x), out=total[1:])
        rows = np.arange(n)
        count = total[np.clip(rows + high + 1, 0, n)] \
            - total[np.clip(rows + low, 0, n)]
        np.copyto(out, count, where=count > 0)
        return out
    step = max(SEGMENT, 4 * size)
    kernel = {"sum": _sum, "mean": _sum, "sd": _sd,
              "min": _extreme, "max": _extreme}[function]
    for start in range(0, n, step):
        if check is not None:
            check()
        rows = min(step, n - start)
        # valores de las ventanas del segmento, en bloques de `size`
        first, last = start + low, start + rows + high
        blocks = np.full((-(-(last - first) // size), size), np.nan)
        inside = slice(max(first, 0), min(last, n))
        blocks.reshape(-1)[inside.start - first:inside.stop - first] = x[inside]
        out[start:start + rows] = kernel(blocks, function, rows)
    return out


def _tails(values, accumulate):
    """Acumulado de cada posición al final de su bloque."""
    return accumulate(values[:, ::-1], axis=1)[:, ::-1]


def _join(blocks, rows):
    """Posiciones en las que empieza y acaba cada una de las ventanas."""
    size = blocks.shape[1]
    return slice(0, rows), slice(size - 1, size - 1 + rows)


def _sum(blocks, function, rows):
    start, end = _join(blocks, rows)
    valid = ~np.isnan(blocks)
    values = np.where(valid, blocks, 0.)
    # si la ventana es un bloque entero, basta con una de las dos partes: la
    # última columna del acumulado solo se usa en ese caso
    heads = np.cumsum(values, axis=1)
    heads[:, -1] = 0
    total = _tails(values, np.cumsum).reshape(-1)[start] \
        + heads.reshape(-1)[end]
    heads = np.cumsum(valid, axis=1)
    heads[:, -1] = 0
    count = _tails(valid, np.cumsum).reshape(-1)[start] \
        + heads.reshape(-1)[end]
    if function == "mean":
        return np.divide(total, count, out=np.full(rows, np.nan),
                         where=count > 0)
    total[count == 0] = np.nan
    return total


def _extreme(blocks, function, rows):
    start, end = _join(blocks, rows)
    # fmin y fmax no hacen caso de los NaN si hay algún otro valor
    ufunc = np.fmin if function == "min" else np.fmax
    tails = _tails(blocks, ufunc.accumulate).reshape(-1)[start]
    heads = ufunc.accumulate(blocks, axis=1).reshape(-1)[end]
    return ufunc(tails, heads)


def _sd(blocks, _, rows):
    """Desviación típica poblacional. Cada parte se mide desde uno de sus
    propios valores (el primero o el último del bloque que no falta), y las dos
    se combinan como en Chan, Golub y LeVeque (1979)."""
    start, end = _join(blocks, rows)
    valid = ~np.isnan(blocks)
    size = blocks.shape[1]
    lines = np.arange(len(blocks))

    def part(origin, accumulate, where, skip_last):
        base = blocks[lines, origin]
        base[np.isnan(base)] = 0       # bloque sin datos
        values = np.where(valid, blocks - base[:, None], 0.)
        pieces = [accumulate(valid).astype(float), accumulate(values)]
        np.square(values, out=values)
        pieces.append(accumulate(values))
        if skip_last:
            for piece in pieces:
                piece[:, -1] = 0
        count, total, squares = (p.reshape(-1)[where] for p in pieces)
        block = np.arange(where.start, where.stop) // size
        mean = np.divide(total, count, out=np.zeros(rows), where=count > 0)
        return count, base[block], mean, \
            np.maximum(squares - total * mean, 0)

    count1, base1, mean1, spread1 = part(
        size - 1 - np.argmax(valid[:, ::-1], axis=1),
        lambda v: _tails(v, np.cumsum), start, False)
    count2, base2, mean2, spread2 = part(
        np.argmax(valid, axis=1), lambda v: np.cumsum(v, axis=1), end, True)
    count = count1 + count2
    distance = (base1 - base2) + (mean1 - mean2)
    both = (count1 > 0) & (count2 > 0)
    spread = spread1 + spread2
    weight = np.divide(count1 * count2, count, out=np.zeros(rows), where=both)
    np.add(spread, distance * distance * weight, out=spread, where=both)
    return np.sqrt(np.divide(spread, count, out=np.full(rows, np.nan),
                             where=count > 0))


# ----------------------------------------------------------------- operaciones
def _missing(result, *args):
    """NaN donde falta algún operando (las comparaciones de numpy dan False)."""
    result = np.asarray(result, dtype=float)
    for arg in args:
        result = np.where(np.isnan(arg), np.nan, result)
    return result


def _finite(result):
    """Sin infinitos: una división por cero, un log(0) o un desbordamiento no
    tienen resultado."""
    infinite = np.isinf(result)
    return np.where(infinite, np.nan, result) if np.any(infinite) else result


def _compare(function):
    return lambda a, b: _missing(function(a, b), a, b)


def _where(condition, yes, no):
    return _missing(np.where(condition != 0, yes, no), condition)


def _round(x, digits):
    """Como `round` de Python: numpy puede fallar en los empates (2,675), que
    se repasan uno a uno."""
    result = np.array(np.round(x, digits), ndmin=1)
    if digits:
        x = np.array(x, ndmin=1)
        scaled = np.abs(x) * 10. ** digits
        tied = np.flatnonzero(
            np.abs(scaled - np.floor(scaled) - 0.5) < 1e-9 * (scaled + 1))
        result[tied] = [round(value, digits) for value in x[tied].tolist()]
    return result


_OPERATIONS = {
    "+": np.add, "-": np.subtract, "*": np.multiply, "neg": np.negative,
    "/": lambda a, b: _finite(np.divide(a, b)),
    "//": lambda a, b: _finite(np.floor_divide(a, b)),
    "%": np.mod,
    "**": lambda a, b: _finite(a ** b),
    "<": _compare(np.less), "<=": _compare(np.less_equal),
    ">": _compare(np.greater), ">=": _compare(np.greater_equal),
    "==": _compare(np.equal), "!=": _compare(np.not_equal),
    "and": lambda a, b: _where(a, b, a), "or": lambda a, b: _where(a, a, b),
    "not": lambda a: _missing(np.equal(a, 0), a),
    "if": lambda yes, condition, no: _where(condition, yes, no),
    "abs": np.abs, "int": np.trunc, "finite": _finite,
    "log": lambda x, base=None: _finite(
        np.log(x) if base is None else _finite(np.log(x)) / _finite(np.log(base))),
    "degrees": np.degrees, "radians": np.radians,
}
_OPERATIONS.update({
    name: (lambda ufunc: lambda *args: _finite(ufunc(*args)))(ufunc)
    for name, ufunc in {
        "sqrt": np.sqrt, "exp": np.exp, "expm1": np.expm1, "log2": np.log2,
        "log10": np.log10, "log1p": np.log1p, "sin": np.sin, "cos": np.cos,
        "tan": np.tan, "asin": np.arcsin, "acos": np.arccos,
        "atan": np.arctan, "atan2": np.arctan2, "sinh": np.sinh,
        "cosh": np.cosh, "tanh": np.tanh, "hypot": np.hypot,
        "floor": np.floor, "ceil": np.ceil}.items()})


def _reduce(function):
    def reduced(*args):
        result = args[0]
        for arg in args[1:]:
            result = function(result, arg)
        return result
    return reduced


_OPERATIONS["rowmin"] = _reduce(np.minimum)
_OPERATIONS["rowmax"] = _reduce(np.maximum)


def evaluate(graph, outputs, columns, n_rows, check=None, progress=None):
    """Calcula los nodos de `outputs`, {nodo: función que recibe la columna}.

    `columns(nombre)` da la columna de una variable. Cada resultado intermedio
    se libera en cuanto deja de hacer falta.
    """
    needed = set(outputs)
    last_use = {}
    for index in range(len(graph.nodes) - 1, -1, -1):
        if index in needed:
            for arg in graph.nodes[index].args:
                last_use.setdefault(arg, index)
                needed.add(arg)
    values = {}
    ordered = sorted(needed)
    with np.errstate(all="ignore"):
        for done, index in enumerate(ordered):
            if check is not None:
                check()
            op, args, param = graph.nodes[index]
            if op == "var":
                value = columns(param)
            elif op == "const":
                value = np.float64(param[0])
            elif op in ("is", "isnot", "present"):
                value = _text(op, values[args[0]], param)
            elif op in ("shift", "window"):
                value = np.broadcast_to(values[args[0]], (n_rows,))
                value = shifted(value, param) if op == "shift" \
                    else window(value, *param, check=check)
            elif op == "round":
                value = _finite(_round(values[args[0]], param))
            else:
                value = _OPERATIONS[op](*(values[a] for a in args))
            if index in outputs:
                stored = outputs[index](value)
                value = value if stored is None else stored
            for arg in set(args):
                if last_use[arg] == index:
                    del values[arg]
            if index in last_use:
                values[index] = value
            if progress is not None:
                progress((done + 1) / len(ordered))


def _text(op, column, param):
    known = np.array([bool(v) for v in column], dtype=bool)
    if op == "present":
        return np.where(known, 1., np.nan)
    same = np.array([v == param for v in column], dtype=bool)
    return np.where(known, same if op == "is" else ~same, np.nan)


# ----------------------------------------------------------- tablas de Orange
def _numeric_values(variable):
    """Valores de una categórica como números, o None si alguno no lo es. El
    lector de CSV toma por categóricas las columnas con pocos valores
    distintos, aunque sean números."""
    try:
        values = [float(value) for value in variable.values]
    except ValueError:
        return None
    return np.array(values) if values and np.all(np.isfinite(values)) else None


def kind_of(variable):
    if variable.is_string or (variable.is_discrete
                              and _numeric_values(variable) is None):
        return TEXT
    return NUMBER


def column_of(data, variable):
    """Columna de `variable`: números, o textos («» si falta)."""
    variable = data.domain[data.domain.index(variable)]
    column = data.get_column(variable)
    if variable.is_string:
        return np.array([StringVariable.str_val(v) if v not in ("", None) else ""
                         for v in column], dtype=object)
    column = np.asarray(column, dtype=float)
    if not variable.is_discrete:
        return column
    values = _numeric_values(variable)
    missing = np.isnan(column)
    codes = np.where(missing, 0, column).astype(int)
    if values is not None:
        return np.where(missing, np.nan, values[codes])
    if not variable.values:
        return np.full(len(column), "", dtype=object)
    column = np.array(variable.values, dtype=object)[codes]
    column[missing] = ""
    return column


def _add_to_graph(graph, definition, names, nodes):
    """Compila una definición. `nodes` tiene el nodo de cada variable."""
    def resolve(text, quoted):
        found = names.find(text, quoted)
        return None if found is None else nodes[found]

    node = graph.compile(parse(definition[1]), resolve)
    if graph.nodes[node].op not in ("var", "shift"):
        node = graph.add("finite", (node,))
    nodes[definition[0]] = node
    return node


class TimeFeature:
    """`compute_value` de una variable temporal.

    Guarda solo texto y variables: las definiciones de las variables nuevas que
    intervienen (la última es la suya) y las originales que usan. No conserva
    datos de ninguna tabla.
    """

    def __init__(self, definitions, variables):
        self.definitions = tuple(tuple(d) for d in definitions)
        self.variables = tuple(variables)
        self._hash = None
        self._compiled = None

    @property
    def expression(self):
        return self.definitions[-1][1]

    def __reduce__(self):
        return type(self), (self.definitions, self.variables)

    def __eq__(self, other):
        return type(self) is type(other) \
            and self.definitions == other.definitions \
            and self.variables == other.variables

    def __hash__(self):
        if self._hash is None:
            self._hash = hash((self.definitions, self.variables))
        return self._hash

    def __repr__(self):
        return f"TimeFeature({self.definitions!r}, {self.variables!r})"

    def _compile(self):
        if self._compiled is None:
            graph, nodes = Graph(), {}
            for variable in self.variables:
                nodes[variable.name] = graph.variable(
                    variable.name, kind_of(variable))
            names = Names([*nodes, *(name for name, _ in self.definitions)])
            for definition in self.definitions:
                node = _add_to_graph(graph, definition, names, nodes)
            self._compiled = graph, node, graph.reach()[node]
        return self._compiled

    def __call__(self, data):
        if isinstance(data, Instance):
            return self._instance(data)
        source, rows = _source_table(data)
        if rows is None:
            return self._compute(source, 0, len(source))
        if not len(rows):
            return np.empty(0)
        first = int(rows.min())
        return self._compute(source, first, int(rows.max()) + 1)[rows - first]

    def _instance(self, instance):
        if isinstance(instance, RowInstance):
            row = instance.row_index
            return float(self._compute(instance.table, row, row + 1)[0])
        table = Table.from_list(instance.domain, [instance])
        return float(self._compute(table, 0, 1)[0])

    def _compute(self, data, first, last):
        """Valores en las filas [first, last) de `data`, leyendo también las
        filas vecinas que haga falta."""
        graph, node, (low, high) = self._compile()
        start = min(max(first + low, 0), first)
        stop = max(min(last + high, len(data)), last)
        variables = {v.name: v for v in self.variables}
        part = data if stop - start == len(data) else data[start:stop]
        out = np.empty(stop - start)

        def column(name):
            variable = variables[name]
            if variable in data.domain:
                return column_of(part, variable)
            # derivada de otro widget: que la calcule con toda la tabla
            whole = data.transform(Domain([], metas=[variable]))
            return column_of(whole, variable)[start:stop]

        def store(value):
            out[:] = value

        evaluate(graph, {node: store}, column, len(out))
        return out[first - start:last - start]


def _source_table(data):
    """Tabla completa de la que `data` es un bloque, y sus filas.

    `Table.from_table` convierte las tablas grandes por bloques (de 5000 filas
    en Orange 3.40) y `compute_value` solo recibe el bloque: sin las filas
    vecinas, los retardos y ventanas saldrían mal en cada frontera. Orange no
    ofrece otra forma de llegar a la tabla, así que se busca en las llamadas en
    curso. Si una versión futura cambia eso, se calcula con lo que llega (lo
    vigila tests/test_timefeatures.py).
    """
    rows = None
    frame = sys._getframe(1)        # pylint: disable=protected-access
    code = _ArrayConversion.get_columns.__code__
    while frame is not None:
        if frame.f_code is code:
            names = frame.f_locals
            source, selection = names.get("source"), names.get("row_indices")
            if names.get("sourceri") is data and source is not data \
                    and source is not None and selection is not None:
                if isinstance(selection, slice):
                    taken = np.arange(*selection.indices(len(source)))
                else:
                    taken = np.arange(len(source))[selection]
                rows = taken if rows is None else taken[rows]
                data = source
        frame = frame.f_back
    return data, rows


def build(definitions, domain):
    """Analiza `definitions` [(nombre, expresión[, meta])] para `domain`.

    Devuelve todas las `Definition` (con su `error`, si lo tienen) y las que se
    pueden calcular, en orden de cálculo. Las que ya están en los datos con la
    misma expresión (la tabla de definiciones de otro constructor, conectada
    junto con sus datos) se marcan como `present` y no se repiten.
    """
    kinds = {v.name: kind_of(v) for v in domain.variables + domain.metas}
    present, pending = {}, []
    for source, (name, expression, *rest) in enumerate(definitions):
        name, expression = name.strip(), expression.strip()
        compute = domain[name].compute_value if name in domain else None
        if isinstance(compute, TimeFeature) \
                and compute.expression == expression:
            present[source] = item = Definition(name, expression, source)
            item.present = True
        else:
            pending.append((source, (name, expression, *rest)))
    found, order = analyze([d for _, d in pending], kinds)
    for item in found:
        item.source = pending[item.source][0]
    return sorted([*present.values(), *found], key=lambda d: d.source), order


def _decimals(definition, domain):
    """Un desplazamiento conserva los decimales de la variable original."""
    keep = {"shift", "min", "max", "neg"}
    if len(definition.uses) == 1 and all(
            kind in ("num", "ref") or rest[0] in keep
            for kind, *rest in definition.code):
        name, = definition.uses
        if name in domain and domain[name].is_continuous \
                and not domain[name].is_time:
            return domain[name].number_of_decimals
    return 3


def make_variables(order, domain):
    """{nombre: variable nueva} de las definiciones válidas."""
    original = {v.name: v for v in domain.variables + domain.metas}
    ancestors, sources, variables = {}, {}, {}
    for item in order:
        own, used = {}, {}
        for name in sorted(item.uses):
            if name in variables:
                own.update(ancestors[name])
                used.update(sources[name])
            else:
                used[name] = original[name]
        own[item.name] = item.expression
        ancestors[item.name], sources[item.name] = own, used
        variables[item.name] = ContinuousVariable(
            item.name, number_of_decimals=_decimals(item, domain),
            compute_value=TimeFeature(own.items(), used.values()))
    return variables


def add_features(data, definitions, order, check=None, progress=None):
    """Tabla con las columnas de `data` y las variables de `order` (en el orden
    en que están en `definitions`), y las que salen sin ningún valor."""
    if not order:
        return data, []
    variables = make_variables(order, data.domain)
    attributes = [d for d in definitions if d.valid and not d.meta]
    metas = [d for d in definitions if d.valid and d.meta]
    old = data.domain
    domain = Domain(
        old.attributes + tuple(variables[d.name] for d in attributes),
        old.class_vars,
        old.metas + tuple(variables[d.name] for d in metas))
    if type(data) not in (Table, Timeseries) \
            or sp.issparse(data.X) or sp.issparse(data.metas):
        # matrices dispersas y tablas con estado propio (Corpus…): que las
        # convierta Orange, con los mismos resultados
        result = data.transform(domain)
        empty = [d for d in attributes + metas if len(data)
                 and np.all(np.isnan(np.asarray(
                     result.get_column(variables[d.name]), dtype=float)))]
        return result, empty

    n_rows = len(data)
    X, M, places = data.X, data.metas, {}
    if attributes:
        offset = len(old.attributes)
        X = np.empty((n_rows, offset + len(attributes)), order="F")
        X[:, :offset] = data.X
        places.update({d.name: (X, offset + i) for i, d in enumerate(attributes)})
    if metas:
        offset = len(old.metas)
        dtype = object if any(v.is_string for v in old.metas) else float
        M = np.empty((n_rows, offset + len(metas)), order="F", dtype=dtype)
        M[:, :offset] = data.metas
        places.update({d.name: (M, offset + i) for i, d in enumerate(metas)})

    graph = Graph()
    nodes = {v.name: graph.variable(v.name, kind_of(v))
             for v in old.variables + old.metas}
    names = Names([*nodes, *variables])
    targets = {}
    for item in order:
        node = _add_to_graph(graph, (item.name, item.expression), names, nodes)
        targets.setdefault(node, []).append(item)

    empty = set()

    def writer(items):
        def write(value):
            view = None
            for item in items:
                array, column = places[item.name]
                array[:, column] = value
                if array is X:
                    view = X[:, column]
            if n_rows and np.all(np.isnan(value)):
                empty.update(item.name for item in items)
            return view
        return write

    evaluate(graph, {node: writer(items) for node, items in targets.items()},
             lambda name: column_of(data, old[name]), n_rows, check, progress)

    result = type(data)()
    result.domain = domain
    with result.unlocked_reference():
        result.X, result.Y, result.metas, result.W = X, data.Y, M, data.W
        result.ids = data.ids
    result.name = data.name
    result.attributes = dict(data.attributes)
    if isinstance(data, Timeseries):
        # los mismos datos y en el mismo orden: no hay que volver a ordenar
        result.time_delta = data.time_delta
        result.set_interpolation(
            data._interp_method,            # pylint: disable=protected-access
            data._interp_multivariate)      # pylint: disable=protected-access
    return result, [d for d in definitions if d.name in empty and d.valid]


def why_empty(definition, n_rows):
    """Motivo de que una variable no tenga ningún valor."""
    uses = [u for found in definition.uses.values() for u in found]
    if uses and all(u.low >= n_rows or u.high <= -n_rows for u in uses):
        return f"el desplazamiento se sale de la tabla, que tiene {n_rows} filas"
    return ("la operación no tiene resultado en ninguna fila: faltan datos, "
            "se divide entre cero, es el logaritmo o la raíz de un negativo…")


# ------------------------------------------------------- tabla de definiciones
def definitions_table(domain, definitions):
    """Tabla (Variable, Expression) con las variables de `domain`, sin
    expresión, y las definiciones válidas."""
    rows = []
    for variable in domain.variables + domain.metas:
        compute = variable.compute_value
        rows.append([variable.name, compute.expression
                     if isinstance(compute, TimeFeature) else ""])
    rows += [[d.name, d.expression] for d in definitions if d.valid]
    result = Table.from_numpy(
        Domain([], metas=[StringVariable("Variable"),
                          StringVariable("Expression")]),
        np.empty((len(rows), 0)), metas=np.array(rows, dtype=object)
        .reshape(len(rows), 2))
    result.name = "Definiciones de variables"
    return result


def read_definitions(table):
    """[(nombre, expresión)] de una tabla con esas dos columnas, sean del tipo
    que sean; la expresión es «» en las variables originales. Lanza
    `ValueError` si faltan las columnas."""
    def find(*names):
        for variable in table.domain.variables + table.domain.metas:
            if variable.name.strip().lower() in names:
                return variable
        raise ValueError(
            "La tabla de definiciones necesita las columnas «Variable» y "
            "«Expression».")

    def texts(variable):
        column = table.get_column(variable)
        if variable.is_string:
            return ["" if v is None or v != v else str(v) for v in column]
        return ["" if np.isnan(v) else variable.str_val(v)
                for v in np.asarray(column, dtype=float)]

    name, expression = find("variable"), find("expression", "expresión",
                                              "expresion")
    rows = []
    for variable, text in zip(texts(name), texts(expression)):
        variable, text = variable.strip(), text.strip()
        if variable or has_expression(text):
            rows.append((variable, text if has_expression(text) else ""))
    return rows

