# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Gualberto Asencio Cortés
# Part of orange_gualbe_ts. See the LICENSE and NOTICE files for details.
#
# The expression language (functions, sign convention of the offsets and
# `shiftBatch` macro) comes from the Time Features Constructor widget of
# TimeFeatures-Orange, by Alejandro Rivas García and Francesc Rodríguez Díaz
# (GPL-3.0-or-later). The implementation is new.

"""Lenguaje de expresiones de las variables temporales.

Analiza las definiciones («nombre, expresión») del Constructor de Variables
Temporales y del Grafo de Dependencias. No evalúa nada ni depende de Orange ni
de Qt: una expresión se traduce a operaciones de una lista cerrada, así que el
texto que llegue en un flujo o en una tabla no puede ejecutar código.

    parse(texto)                  texto -> código (lista postfija)
    Graph.compile(código, ...)    código -> nodos, con comprobación de tipos
    analyze(definiciones, ...)    nombres, dependencias, ciclos y errores
"""
import re
import unicodedata
from collections import namedtuple
from functools import lru_cache

MAX_LENGTH = 20_000     # caracteres de una expresión
MAX_DEPTH = 60          # paréntesis (o signos **, not, if) anidados
MAX_BATCH = 10_000      # variables de un shiftBatch
MAX_OFFSET = 2 ** 40    # filas de un desplazamiento


class ExpressionError(ValueError):
    """Expresión no válida; el mensaje se enseña tal cual al usuario."""


# ------------------------------------------------------------------ funciones
Function = namedtuple("Function", "name signature min_args max_args help")


def _functions(*rows):
    return {row[0]: Function(*row) for row in rows}


WINDOW = _functions(
    ("sum", "sum(x, inf, sup)", 3, 3, "Suma en la ventana [t+inf, t+sup]"),
    ("mean", "mean(x, inf, sup)", 3, 3, "Media en la ventana [t+inf, t+sup]"),
    ("count", "count(x, inf, sup)", 3, 3,
     "Número de valores presentes en la ventana [t+inf, t+sup]"),
    ("min", "min(x, inf, sup)", 3, 3, "Mínimo en la ventana [t+inf, t+sup]"),
    ("max", "max(x, inf, sup)", 3, 3, "Máximo en la ventana [t+inf, t+sup]"),
    ("sd", "sd(x, inf, sup)", 3, 3,
     "Desviación típica poblacional en la ventana [t+inf, t+sup]"),
)
TEMPORAL = {
    **_functions(("shift", "shift(x, k)", 2, 2,
                  "Valor de x en la fila t+k (k negativo: pasado)")),
    **WINDOW,
    **_functions(("shiftBatch", "shiftBatch(x, n)", 2, 2,
                  "Genera n variables: de shift(x, -1) a shift(x, -n)")),
}
ELEMENTWISE = _functions(
    ("abs", "abs(x)", 1, 1, "Valor absoluto"),
    ("int", "int(x)", 1, 1, "Parte entera (quita los decimales)"),
    ("float", "float(x)", 1, 1, "Número real"),
    ("pow", "pow(x, y)", 2, 2, "Potencia, igual que x ** y"),
    ("round", "round(x, d)", 1, 2, "Redondeo a d decimales (0 si no se indica)"),
    ("sqrt", "sqrt(x)", 1, 1, "Raíz cuadrada"),
    ("exp", "exp(x)", 1, 1, "Exponencial"),
    ("expm1", "expm1(x)", 1, 1, "exp(x) - 1"),
    ("log", "log(x, b)", 1, 2, "Logaritmo en base b (natural si no se indica)"),
    ("log2", "log2(x)", 1, 1, "Logaritmo en base 2"),
    ("log10", "log10(x)", 1, 1, "Logaritmo en base 10"),
    ("log1p", "log1p(x)", 1, 1, "log(1 + x)"),
    ("sin", "sin(x)", 1, 1, "Seno (radianes)"),
    ("cos", "cos(x)", 1, 1, "Coseno (radianes)"),
    ("tan", "tan(x)", 1, 1, "Tangente (radianes)"),
    ("asin", "asin(x)", 1, 1, "Arco seno"),
    ("acos", "acos(x)", 1, 1, "Arco coseno"),
    ("atan", "atan(x)", 1, 1, "Arco tangente"),
    ("atan2", "atan2(y, x)", 2, 2, "Ángulo del punto (x, y)"),
    ("sinh", "sinh(x)", 1, 1, "Seno hiperbólico"),
    ("cosh", "cosh(x)", 1, 1, "Coseno hiperbólico"),
    ("tanh", "tanh(x)", 1, 1, "Tangente hiperbólica"),
    ("hypot", "hypot(x, y)", 2, 2, "Raíz de x² + y²"),
    ("floor", "floor(x)", 1, 1, "Redondeo hacia abajo"),
    ("ceil", "ceil(x)", 1, 1, "Redondeo hacia arriba"),
    ("degrees", "degrees(x)", 1, 1, "Radianes a grados"),
    ("radians", "radians(x)", 1, 1, "Grados a radianes"),
)
FUNCTIONS = {**ELEMENTWISE, **TEMPORAL}
CONSTANTS = {
    "pi": (3.141592653589793, False), "e": (2.718281828459045, False),
    "nan": (float("nan"), False), "True": (1, False), "False": (0, False)}
KEYWORDS = {"if", "else", "and", "or", "not"}
NO_EXPRESSION = {"", "?", "nan", "none", "~"}


def has_expression(text):
    """Falso para las variables originales de una tabla de definiciones."""
    return text.strip().lower() not in NO_EXPRESSION


# -------------------------------------------------------------------- nombres
def sanitized_name(name):
    """Nombre con el que se escribe una variable en una expresión: lo que no
    sea letra, dígito o «_» pasa a «_» (`PM2.5` -> `PM2_5`)."""
    name = re.sub(r"\W", "_", unicodedata.normalize("NFKC", name))
    return "_" + name if not name or name[0].isdigit() else name


class Names:
    """Encuentra la variable a la que se refiere un nombre de una expresión:
    primero el nombre exacto y, si no lo hay, el saneado."""

    def __init__(self, names):
        self.exact = set()
        self.sanitized = {}
        for name in names:
            if name not in self.exact:
                self.exact.add(name)
                self.sanitized.setdefault(sanitized_name(name), []).append(name)

    def find(self, text, quoted=False):
        if text in self.exact:
            return text
        if quoted:
            return None
        found = self.sanitized.get(unicodedata.normalize("NFKC", text), ())
        if len(found) > 1:
            raise ExpressionError(
                "«{}» puede ser {}: escribe el nombre exacto entre acentos "
                "graves, por ejemplo `{}`".format(
                    text, " o ".join(f"«{n}»" for n in found), found[0]))
        return found[0] if found else None

    def reference(self, name):
        """Texto con el que se escribe `name` en una expresión."""
        text = sanitized_name(name)
        try:
            if text not in KEYWORDS and self.find(text) == name:
                return text
        except ExpressionError:
            pass
        return "`" + name.replace("`", "``") + "`"


# ------------------------------------------------------------------- análisis
_TOKEN = re.compile(r"""
    (?P<space>\s+)
  | (?P<number>(?:[0-9]+\.?[0-9]*|\.[0-9]+)(?:[eE][+-]?[0-9]+)?)
  | (?P<name>[^\W\d]\w*)
  | (?P<quoted>`(?:[^`]|``)*`)
  | (?P<text>"[^"]*"|'[^']*')
  | (?P<op>\*\*|//|<=|>=|==|!=|[-+*/%<>(),])
""", re.VERBOSE)

_COMPARE = {"<", "<=", ">", ">=", "==", "!="}
_PRECEDENCE = {"or": 1, "and": 2, **dict.fromkeys(_COMPARE, 4),
               "+": 5, "-": 5, "*": 6, "/": 6, "//": 6, "%": 6}
_HINTS = {
    "=": "para comparar usa «==»",
    "^": "para elevar a una potencia usa «**»",
    ".": "si es parte del nombre de una variable, escribe «_» en su lugar o "
         "pon el nombre entre acentos graves",
    ";": "los argumentos se separan con comas",
    "&": "usa «and»", "|": "usa «or»",
    "−": "para restar usa el guion normal «-»",
    "–": "para restar usa el guion normal «-»",
    "—": "para restar usa el guion normal «-»",
    "×": "para multiplicar usa «*»", "·": "para multiplicar usa «*»",
    "÷": "para dividir usa «/»",
    "“": "usa comillas rectas", "”": "usa comillas rectas",
    "«": "usa comillas rectas", "´": "el acento grave es «`»",
    "[": "solo hay paréntesis: «(» y «)»", "{": "solo hay paréntesis: «(» y «)»",
}


def _tokenize(text):
    tokens, pos = [], 0
    while pos < len(text):
        match = _TOKEN.match(text, pos)
        if match is None:
            char = text[pos]
            if char in "\"'`":
                raise ExpressionError(f"falta cerrar las comillas «{char}»")
            hint = _HINTS.get(char)
            raise ExpressionError(
                f"carácter no admitido «{char}»" + (f": {hint}" if hint else ""))
        if match.lastgroup != "space":
            tokens.append((match.lastgroup, match.group()))
        pos = match.end()
    tokens.append(("end", ""))
    return tokens


class _Parser:
    """Analizador por precedencias, las mismas que en Python. Emite código
    postfijo en una lista plana: ni evaluar ni recorrer una suma de mil
    términos necesita recursión."""

    def __init__(self, text):
        self.tokens = _tokenize(text)
        self.pos = 0
        self.depth = 0
        self.code = []

    def run(self):
        self.ternary()
        if self.kind != "end":
            self.unexpected()
        return tuple(self.code)

    @property
    def kind(self):
        return self.tokens[self.pos][0]

    @property
    def value(self):
        return self.tokens[self.pos][1]

    def at(self, *values):
        return self.kind in ("op", "name") and self.value in values

    def take(self):
        token = self.tokens[self.pos]
        self.pos += 1
        return token

    def expect(self, value, message):
        if not self.at(value):
            if self.kind == "end":
                raise ExpressionError(message)
            self.unexpected()
        self.pos += 1

    def unexpected(self):
        if self.kind == "end":
            raise ExpressionError("la expresión está incompleta")
        previous = self.tokens[self.pos - 1] if self.pos else ("op", "")
        if self.kind in ("name", "number", "quoted", "text") \
                and self.value not in KEYWORDS \
                and previous[0] != "op" and previous[1] not in KEYWORDS:
            raise ExpressionError(
                f"falta un operador entre «{previous[1]}» y «{self.value}»")
        raise ExpressionError(f"no se esperaba «{self.value}»")

    def enter(self):
        self.depth += 1
        if self.depth > MAX_DEPTH:
            raise ExpressionError("la expresión está demasiado anidada")

    def ternary(self):
        self.enter()
        self.binary(1)
        if self.at("if"):
            self.take()
            self.binary(1)
            self.expect("else", "falta «else» en «a if condición else b»")
            self.ternary()
            self.code.append(("op", "if", 3))
        self.depth -= 1

    def binary(self, minimum):
        if minimum <= 3 and self.at("not"):
            self.take()
            self.enter()
            self.binary(3)
            self.depth -= 1
            self.code.append(("op", "not", 1))
        else:
            self.unary()
        while self.kind in ("op", "name") \
                and _PRECEDENCE.get(self.value, 0) >= minimum:
            op = self.take()[1]
            self.binary(_PRECEDENCE[op] + 1)
            # `a < b < c` es `a < b and b < c`: «chain» compara y vuelve a dejar
            # `b` en la pila, para no repetir su código
            chained = 0
            while op in _COMPARE and self.at(*_COMPARE):
                self.code.append(("chain", op))
                chained += 1
                op = self.take()[1]
                self.binary(_PRECEDENCE[op] + 1)
            self.code.append(("op", op, 2))
            self.code.extend([("op", "and", 2)] * chained)

    def unary(self):
        negative, signs = False, False
        while self.at("+", "-"):
            signs = True
            negative ^= self.take()[1] == "-"
        self.atom()
        if self.at("**"):
            self.take()
            self.enter()
            self.unary()
            self.depth -= 1
            self.code.append(("op", "**", 2))
        if signs:
            self.code.append(("op", "neg" if negative else "pos", 1))

    def atom(self):
        kind, value = self.tokens[self.pos]
        if kind == "number":
            self.take()
            whole = value.isdigit() and len(value) <= 15
            self.code.append(("num", int(value) if whole else float(value), whole))
        elif kind == "text":
            self.take()
            self.code.append(("text", value[1:-1]))
        elif kind == "quoted":
            self.take()
            self.code.append(("ref", value[1:-1].replace("``", "`"), True))
        elif kind == "name" and value not in KEYWORDS:
            self.take()
            if self.at("("):
                self.call(value)
            else:
                self.code.append(("ref", value, False))
        elif self.at("("):
            self.take()
            self.ternary()
            self.expect(")", "falta cerrar un paréntesis")
        else:
            self.unexpected()

    def call(self, name):
        if name not in FUNCTIONS:
            raise ExpressionError(f"no existe la función «{name}»")
        self.take()
        count = 0
        if not self.at(")"):
            self.ternary()
            count = 1
            while self.at(","):
                self.take()
                self.ternary()
                count += 1
        self.expect(")", f"falta cerrar el paréntesis de «{name}(»")
        function = FUNCTIONS[name]
        maximum = None if name in ("min", "max") else function.max_args
        minimum = 2 if name in ("min", "max") else function.min_args
        if count < minimum or maximum is not None and count > maximum:
            raise ExpressionError(
                f"«{name}» se escribe {function.signature}: "
                f"tiene {count} argumento{'' if count == 1 else 's'}")
        self.code.append(("call", name, count))


@lru_cache(maxsize=8192)
def parse(text):
    """Traduce `text` a código postfijo o lanza `ExpressionError`."""
    if len(text) > MAX_LENGTH:
        raise ExpressionError("la expresión es demasiado larga")
    if not text.strip():
        raise ExpressionError("falta la expresión")
    return _Parser(text).run()


# --------------------------------------------------------------------- nodos
#: op, nodos de los que depende y parámetros
Node = namedtuple("Node", "op args param")
NUMBER, TEXT, LITERAL, ANY = "número", "texto", "literal", "cualquiera"


class Graph:
    """Operaciones de una o varias expresiones, sin repetir las iguales. Un
    nodo siempre va detrás de los que usa."""

    def __init__(self):
        self.nodes = []
        self.kinds = []
        self._index = {}

    def add(self, op, args=(), param=None, kind=NUMBER):
        node = Node(op, args, param)
        index = self._index.get(node)
        if index is None:
            index = self._index[node] = len(self.nodes)
            self.nodes.append(node)
            self.kinds.append(kind)
        return index

    def variable(self, name, kind=NUMBER):
        return self.add("var", param=name, kind=kind)

    def compile(self, code, resolve):
        """Añade `code`. `resolve(nombre, entre_comillas)` devuelve el nodo de
        una variable, o None si no existe."""
        stack = []
        for instruction in code:
            kind = instruction[0]
            if kind == "num":
                stack.append(self.add("const", param=instruction[1:]))
            elif kind == "text":
                stack.append(self.add("literal", param=instruction[1],
                                      kind=LITERAL))
            elif kind == "ref":
                stack.append(self._reference(*instruction[1:], resolve))
            elif kind == "chain":
                right = stack.pop()
                stack += [self._operator(instruction[1], (stack.pop(), right)),
                          right]
            else:
                _, name, count = instruction
                args = tuple(stack[len(stack) - count:])
                del stack[len(stack) - count:]
                stack.append(self._operator(name, args) if kind == "op"
                             else self._call(name, args))
        result, = stack
        self._numeric(result)
        return result

    def _reference(self, name, quoted, resolve):
        node = resolve(name, quoted)
        if node is not None:
            return node
        if not quoted and name in CONSTANTS:
            return self.add("const", param=CONSTANTS[name])
        raise ExpressionError(f"no existe la variable «{name}»")

    def _integer(self, node):
        """Valor del nodo si es una constante entera; si no, None."""
        op, _, param = self.nodes[node]
        return param[0] if op == "const" and param[1] else None

    def _numeric(self, *args):
        for node in args:
            if self.kinds[node] == LITERAL:
                raise ExpressionError(
                    "un texto entre comillas solo se puede comparar (== o !=) "
                    "con una variable categórica o de texto")
            if self.kinds[node] == TEXT:
                raise ExpressionError(
                    "«{}» no es numérica: solo se puede contar (count) o "
                    "comparar (== o !=) con un texto entre comillas".format(
                        self.nodes[node].param))

    def _operator(self, op, args):
        if op in ("==", "!=") and any(self.kinds[a] == LITERAL for a in args):
            left, right = args
            if self.kinds[left] == LITERAL:
                left, right = right, left
            if self.kinds[left] in (LITERAL, NUMBER):
                raise ExpressionError(
                    "solo se puede comparar con un texto entre comillas una "
                    "variable categórica o de texto")
            return self.add("is" if op == "==" else "isnot", (left,),
                            self.nodes[right].param)
        self._numeric(*args)
        values = [self._integer(a) for a in args]
        if None not in values:
            result = {"neg": lambda a: -a, "pos": lambda a: a,
                      "+": lambda a, b: a + b, "-": lambda a, b: a - b,
                      "*": lambda a, b: a * b}.get(op)
            if result is not None:
                value = result(*values)
                if abs(value) <= 2 ** 53:
                    return self.add("const", param=(value, True))
        if op == "pos":
            return args[0]
        return self.add(op, args)

    def _call(self, name, args):
        if name == "shiftBatch":
            raise ExpressionError(
                "«shiftBatch» genera varias variables: tiene que ser toda la "
                "expresión, como shiftBatch(x, 24)")
        limits = [self._integer(a) for a in args[1:]]
        # min(x, -2, 0) es una ventana; min(x, y) o min(x, 10), el menor de
        # los valores de la fila
        if name in ("min", "max") and (len(args) != 3 or None in limits):
            self._numeric(*args)
            return self.add("row" + name, args)
        if name == "shift" or name in WINDOW:
            if None in limits:
                raise ExpressionError(
                    f"en {FUNCTIONS[name].signature}, los desplazamientos "
                    "tienen que ser números enteros")
            if any(abs(limit) > MAX_OFFSET for limit in limits):
                raise ExpressionError("el desplazamiento es demasiado grande")
        if name == "shift":
            self._numeric(args[0])
            return self.add("shift", args[:1], limits[0])
        if name in WINDOW:
            low, high = limits
            if low > high:
                raise ExpressionError(
                    f"en {FUNCTIONS[name].signature}, inf ({low}) no puede ser "
                    f"mayor que sup ({high})")
            if name == "count" and self.kinds[args[0]] == TEXT:
                args = (self.add("present", args[:1]),)
            self._numeric(args[0])
            return self.add("window", args[:1], (name, low, high))
        self._numeric(*args)
        if name == "float":
            return args[0]
        if name == "pow":
            return self.add("**", args)
        if name == "round":
            digits = limits[0] if limits else 0
            if digits is None or abs(digits) > 300:
                raise ExpressionError(
                    "el número de decimales de «round» tiene que ser un entero")
            return self.add("round", args[:1], digits)
        return self.add(name, args)

    def reach(self):
        """Por nodo, las filas (primera, última), respecto a t, que hay que
        tener delante para calcularlo en t.

        Siempre incluyen la 0: en `shift(shift(x, 7), -7)`, la fila t sale de
        x en t, pero pasando por el valor intermedio de la fila t-7."""
        reach = []
        for op, args, param in self.nodes:
            low = min((reach[a][0] for a in args), default=0)
            high = max((reach[a][1] for a in args), default=0)
            first, last = _offsets(op, param)
            reach.append((min(low + first, 0), max(high + last, 0)))
        return reach


def _offsets(op, param):
    if op == "shift":
        return param, param
    if op == "window":
        return param[1], param[2]
    return 0, 0


# -------------------------------------------------------------- dependencias
#: Uso de una variable: filas [t+low, t+high] y función de ventana (o None)
Use = namedtuple("Use", "low high function")


def _uses(graph, result):
    """Variables que usa el nodo `result`: {nombre: {Use, ...}}."""
    needed = {result}
    for index in range(result, -1, -1):
        if index in needed:
            needed.update(graph.nodes[index].args)
    uses = {}
    for index in sorted(needed):
        op, args, param = graph.nodes[index]
        if op == "var":
            uses[index] = {param: {Use(0, 0, None)}}
            continue
        merged = {}
        low, high = _offsets(op, param)
        for arg in args:
            for name, found in uses[arg].items():
                if op == "window":
                    found = {Use(u.low + low, u.high + high, param[0])
                             for u in found}
                elif op == "shift":
                    found = {Use(u.low + low, u.high + high, u.function)
                             for u in found}
                merged[name] = merged[name] | found if name in merged else found
        uses[index] = merged
    return uses[result]


def offset_text(offset):
    return "t" if offset == 0 else f"t{offset:+d}"


def uses_text(uses, limit=4):
    """Descripción breve: «t-1, t-5», «t-24…t-1» o «mean [t-24, t]»."""
    singles = sorted({u.low for u in uses if u.function is None and u.low == u.high},
                     key=lambda k: (abs(k), k))
    parts = []
    ordered = sorted(singles)
    runs = []
    for offset in ordered:
        if runs and runs[-1][1] == offset - 1:
            runs[-1][1] = offset
        else:
            runs.append([offset, offset])
    for low, high in sorted(runs, key=lambda r: min(abs(r[0]), abs(r[1]))):
        if high - low >= 2:
            parts.append(f"{offset_text(low)}…{offset_text(high)}")
        else:
            step = range(high, low - 1, -1) if high <= 0 else range(low, high + 1)
            parts.extend(offset_text(k) for k in step)
    for use in sorted(u for u in uses if u.function is not None):
        parts.append("{} [{}, {}]".format(
            use.function, offset_text(use.low), offset_text(use.high)))
    if len(parts) > limit:
        parts = parts[:limit - 1] + [f"+{len(parts) - limit + 1}"]
    return ", ".join(parts)


# ------------------------------------------------------------- definiciones
class Definition:
    """Una variable nueva, ya analizada.

    `source` es la posición de la definición original (un `shiftBatch` da lugar
    a varias variables) y `uses`, de qué variables depende y en qué filas.
    """

    def __init__(self, name, expression, source, meta=False):
        self.name = name
        self.expression = expression
        self.source = source
        self.meta = meta
        self.error = None
        self.code = None
        self.uses = {}
        self.present = False    # ya está calculada en los datos

    @property
    def valid(self):
        return self.error is None and not self.present

    def __repr__(self):
        return f"<{self.name} := {self.expression}" \
               + (f" [{self.error}]>" if self.error else ">")


_BATCH = re.compile(
    r"\s*shiftBatch\s*\(\s*(?P<ref>[^\W\d]\w*|`(?:[^`]|``)*`)\s*,"
    r"\s*(?P<n>[0-9]{1,9})\s*\)\s*\Z")


def expand_batch(name, expression):
    """[(nombre, expresión)] de un `shiftBatch(x, n)`; None si no lo es."""
    match = _BATCH.match(expression)
    if match is None:
        return None
    ref, count = match.group("ref"), int(match.group("n"))
    if not 1 <= count <= MAX_BATCH:
        raise ExpressionError(
            f"en shiftBatch(x, n), n tiene que estar entre 1 y {MAX_BATCH}")
    base = ref[1:-1].replace("``", "`") if ref[0] == "`" else ref
    return [(f"{name}_{base}_t-{k}", f"shift({ref},-{k})")
            for k in range(1, count + 1)]


def analyze(definitions, kinds, *, open_world=False):
    """Analiza `definitions`, una lista de (nombre, expresión[, meta]).

    `kinds` da las variables que ya existen, {nombre: NUMBER, TEXT o ANY}. Con
    `open_world`, un nombre desconocido se da por una variable original en vez
    de ser un error (tablas de definiciones sin los datos delante).

    Devuelve todas las `Definition`, en su orden, cada una con su `error` si no
    se puede calcular, y las válidas en orden de cálculo.
    """
    result = []
    for source, (name, expression, *rest) in enumerate(definitions):
        meta = bool(rest and rest[0])
        name, expression = name.strip(), expression.strip()
        try:
            batch = expand_batch(name, expression)
        except ExpressionError as ex:
            batch = None
            result.append(Definition(name, expression, source, meta))
            result[-1].error = str(ex)
            continue
        for item in batch or [(name, expression)]:
            result.append(Definition(*item, source, meta))

    # nombres repetidos: manda la primera
    by_name = {}
    for item in result:
        if item.error:
            continue
        if not item.name:
            item.error = "falta el nombre de la variable"
        elif item.name in kinds:
            item.error = "nombre repetido: ya hay una variable «{}» en los " \
                         "datos".format(item.name)
        elif item.name in by_name:
            item.error = "nombre repetido: ya hay otra definición de " \
                         "«{}»".format(item.name)
        else:
            by_name[item.name] = item

    names = Names([*kinds, *by_name])
    for item in result:
        if item.error:
            continue
        graph = Graph()

        def resolve(text, quoted, graph=graph):
            found = names.find(text, quoted)
            if found is None:
                if not open_world or not quoted and text in CONSTANTS:
                    return None
                found = text
            return graph.variable(found, NUMBER if found in by_name
                                  else kinds.get(found, ANY))

        try:
            item.code = parse(item.expression)
            item.uses = _uses(graph, graph.compile(item.code, resolve))
        except ExpressionError as ex:
            item.error = str(ex)
    return result, _sort(result, by_name)


def _sort(definitions, by_name):
    """Orden de cálculo (cada variable, detrás de las que usa). Marca los
    ciclos y las que dependen de una variable con errores."""
    needs = {d.name: [n for n in d.uses if n in by_name]
             for d in by_name.values()}
    users = {name: [] for name in by_name}
    pending = {}
    for name, used in needs.items():
        pending[name] = len(used)
        for other in used:
            users[other].append(name)
    ready = [name for name in by_name if not pending[name]]
    order = []
    for name in ready:        # `ready` crece mientras se recorre
        item = by_name[name]
        failed = next((n for n in needs[name] if by_name[n].error), None)
        if item.error is None and failed is not None:
            item.error = f"depende de «{failed}», que tiene errores"
        if item.error is None:
            order.append(item)
        for user in users[name]:
            pending[user] -= 1
            if not pending[user]:
                ready.append(user)

    left = {name for name, count in pending.items() if count}
    for name in [n for n in by_name if n in left]:
        if by_name[name].error is not None:
            continue
        # sigue dependencias pendientes hasta repetir una, que es el ciclo, o
        # dar con una ya resuelta; cada variable se visita una sola vez
        path, position, current = [], {}, name
        while current not in position and by_name[current].error is None:
            position[current] = len(path)
            path.append(current)
            current = next(n for n in needs[current] if n in left)
        start = position.get(current, len(path))
        cycle = path[start:]
        shown = cycle + cycle[:1]
        if len(shown) > 6:
            shown = shown[:3] + ["…"] + shown[-2:]
        for member in cycle:
            by_name[member].error = \
                "se define a partir de sí misma: " + " → ".join(shown)
        for member, following in zip(path[:start], path[1:] + [current]):
            by_name[member].error = \
                f"depende de «{following}», que tiene errores"
    return order
