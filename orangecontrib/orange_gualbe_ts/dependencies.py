# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Gualberto Asencio Cortés
# Part of orange_gualbe_ts. See the LICENSE and NOTICE files for details.
#
# The idea of drawing the dependencies of a table of definitions comes from the
# Variable Dependency Graph widget of TimeFeatures-Orange, by Alejandro Rivas
# García and Francesc Rodríguez Díaz (GPL-3.0-or-later). The implementation is
# new.

"""Grafo de dependencias de unas definiciones y su colocación en el plano.

Sin Qt: `DependencyGraph` saca los nodos y las aristas con el analizador de
`expressions`, `grouped` junta los retardos de una misma variable y `layout`
reparte los nodos en capas, de las variables originales a las derivadas.
"""
import math
from collections import defaultdict

from orangecontrib.orange_gualbe_ts.expressions import (
    ANY, analyze, uses_text)

#: retardos sueltos de una variable a partir de los cuales se agrupan
MIN_GROUP = 4


class Node:
    def __init__(self, name, expression="", original=False, error=None):
        self.name = name
        self.expression = expression
        self.original = original
        self.error = error
        self.members = ()       # nodos que reúne, si es un grupo

    def __repr__(self):
        return f"<{self.name}>"


class Edge:
    """`target` se calcula a partir de `source`, en las filas de `uses`."""

    def __init__(self, source, target, uses):
        self.source = source
        self.target = target
        self.uses = uses

    @property
    def label(self):
        return uses_text(self.uses)

    @property
    def rows(self):
        """Primera y última fila, respecto a t."""
        return min(u.low for u in self.uses), max(u.high for u in self.uses)


class DependencyGraph:
    """Nodos y aristas (entre posiciones de `nodes`).

    `repeated` son las definiciones descartadas por repetir un nombre y
    `unlisted`, las variables que se usan y no están en la tabla.
    """

    def __init__(self, nodes=(), edges=()):
        self.nodes = list(nodes)
        self.edges = list(edges)
        self.repeated = []
        self.unlisted = []

    @classmethod
    def from_definitions(cls, rows):
        """`rows`: [(nombre, expresión)], sin expresión en las originales."""
        graph = cls()
        position = {}

        def add(node):
            position[node.name] = len(graph.nodes)
            graph.nodes.append(node)

        for name, expression in rows:
            if not expression and name not in position:
                add(Node(name, original=True))
        listed = bool(position)
        definitions, _ = analyze(
            [row for row in rows if row[1]], dict.fromkeys(position, ANY),
            open_world=True)
        derived = []
        for item in definitions:
            if item.name in position or not item.name:
                graph.repeated.append(item)
            else:
                derived.append(item)
                add(Node(item.name, item.expression, error=item.error))
        for item in derived:
            for name, uses in item.uses.items():
                if name not in position:
                    add(Node(name, original=True))
                    if listed:
                        graph.unlisted.append(name)
                graph.edges.append(
                    Edge(position[name], position[item.name], uses))
        return graph

    def neighbours(self):
        """(de quién depende, a quién alimenta) cada nodo."""
        parents = [[] for _ in self.nodes]
        children = [[] for _ in self.nodes]
        for edge in self.edges:
            parents[edge.target].append(edge.source)
            children[edge.source].append(edge.target)
        return parents, children

    def grouped(self, expanded=()):
        """Copia en la que los retardos sueltos de una variable (los que nadie
        más usa) son un solo nodo, salvo los de las variables de `expanded`."""
        _, children = self.neighbours()
        incoming = defaultdict(list)
        for edge in self.edges:
            incoming[edge.target].append(edge)
        groups = defaultdict(list)
        for index, node in enumerate(self.nodes):
            if node.error or node.original or children[index] \
                    or len(incoming[index]) != 1:
                continue
            edge, = incoming[index]
            low, high = edge.rows
            if low == high != 0 and len(edge.uses) == 1 \
                    and next(iter(edge.uses)).function is None \
                    and node.expression.lstrip().startswith("shift") \
                    and node.expression.count("(") == 1 \
                    and node.expression.rstrip().endswith(")") \
                    and self.nodes[edge.source].name not in expanded:
                groups[edge.source].append((low, index, edge))
        groups = {source: sorted(found, key=lambda g: (abs(g[0]), g[1]))
                  for source, found in groups.items() if len(found) >= MIN_GROUP}
        inside = {index for found in groups.values() for _, index, _ in found}
        result, position = DependencyGraph(), {}
        for index, node in enumerate(self.nodes):
            if index not in inside:
                position[index] = len(result.nodes)
                result.nodes.append(node)
        result.edges = [Edge(position[e.source], position[e.target], e.uses)
                        for e in self.edges if e.target not in inside]
        for source, found in groups.items():
            name = self.nodes[source].name
            kind = "retardos" if all(low < 0 for low, *_ in found) else \
                "adelantos" if all(low > 0 for low, *_ in found) else \
                "desplazamientos"
            group = Node(f"{len(found)} {kind} de {name}")
            group.members = tuple(self.nodes[index] for _, index, _ in found)
            result.edges.append(Edge(
                position[source], len(result.nodes),
                set().union(*(edge.uses for *_, edge in found))))
            result.nodes.append(group)
        return result


def reachable(start, neighbours):
    """Nodos a los que se llega desde `start`, sin contarlo."""
    found, pending = set(), [start]
    while pending:
        for node in neighbours[pending.pop()]:
            if node not in found:
                found.add(node)
                pending.append(node)
    found.discard(start)
    return found


def _layers(parents, children):
    """Capa de cada nodo: una más que la mayor de las que usa."""
    count = len(parents)
    waiting = [len(p) for p in parents]
    layer, done = [0] * count, [False] * count
    ready = [i for i in range(count) if not waiting[i]]
    following = 0
    while True:
        while ready:
            node = ready.pop()
            done[node] = True
            for child in children[node]:
                if not done[child]:
                    layer[child] = max(layer[child], layer[node] + 1)
                    waiting[child] -= 1
                    if not waiting[child]:
                        ready.append(child)
        # si queda algo es un ciclo: se corta por el primero que haya
        while following < count and done[following]:
            following += 1
        if following == count:
            return layer
        ready.append(following)


class Route:
    """Recorrido de una flecha.

    `points` son puntos (x, y). Hacia delante, alternan el borde derecho de una
    columna y el izquierdo de la siguiente: entre los dos, la flecha cambia de
    altura, y dentro de una columna va recta por un hueco reservado. Si `back`,
    son las esquinas de un rodeo por encima del grafo (flechas que cierran un
    ciclo). `label` es el centro de la etiqueta.
    """

    def __init__(self, points, label, back=False):
        self.points = points
        self.label = label
        self.back = back


GAP_Y = 14.             # entre dos nodos de una columna
LANE_GAP = 11.          # entre una flecha que cruza la columna y su vecino
MIN_GAP_X, LAYER_GAP_X = 60., 100.
LABEL_MARGIN = 44.      # lo que sobra del hueco a los lados de una etiqueta


def layout(graph, sizes, label_widths):
    """Coloca el grafo de izquierda (originales) a derecha.

    `sizes` son los (ancho, alto) de los nodos y `label_widths`, los anchos de
    las etiquetas de las aristas. Devuelve el centro de cada nodo y el `Route`
    de cada arista.

    Los nodos van en columnas: una por capa o varias, si la capa tiene muchos.
    Ninguna flecha pasa por detrás de un nodo que no sea suyo: las que se saltan
    columnas las cruzan por un hueco reservado, que comparten todas las que salen
    de la misma variable.
    """
    if not graph.nodes:
        return [], []
    parents, children = graph.neighbours()
    layer = _layers(parents, children)
    columns, first_of_layer = _columns(graph, sizes, layer, parents, children)
    column_of = {n: i for i, nodes in enumerate(columns) for n in nodes}

    # huecos: un nodo ficticio por variable y columna que crucen sus flechas
    count = len(graph.nodes)
    sizes = list(sizes)
    parents, children = [[] for _ in sizes], [[] for _ in sizes]
    lanes = {}
    forward = [column_of[e.source] < column_of[e.target] for e in graph.edges]
    for edge, ahead in zip(graph.edges, forward):
        if not ahead:
            continue
        previous = edge.source
        for column in range(column_of[edge.source] + 1, column_of[edge.target]):
            key = edge.source, column
            if key not in lanes:
                lanes[key] = len(sizes)
                sizes.append((0., 0.))
                parents.append([previous])
                children.append([])
                children[previous].append(lanes[key])
                columns[column].append(lanes[key])
            previous = lanes[key]
        children[previous].append(edge.target)
        parents[edge.target].append(previous)

    _order(columns, parents, children)
    heights = _heights(columns, parents, children, sizes, count)

    # bordes de las columnas: entre dos caben las etiquetas que van ahí
    widths = [max((sizes[n][0] for n in nodes), default=0.) for nodes in columns]
    gaps = [LAYER_GAP_X if i in first_of_layer else MIN_GAP_X
            for i in range(len(columns))]
    for edge, ahead, width in zip(graph.edges, forward, label_widths):
        if ahead:
            column = column_of[edge.target]
            gaps[column] = max(gaps[column], width + LABEL_MARGIN)
    left, x = [], 0.
    for i, width in enumerate(widths):
        x += gaps[i] if i else 0.
        left.append(x)
        x += width
    right = [x + width for x, width in zip(left, widths)]

    positions = [((left[column_of[n]] + right[column_of[n]]) / 2, heights[n])
                 for n in range(count)]
    top = min(heights[n] - sizes[n][1] / 2 for n in range(count))
    routes, backwards = [], 0
    for edge, ahead in zip(graph.edges, forward):
        source, target = column_of[edge.source], column_of[edge.target]
        start, end = heights[edge.source], heights[edge.target]
        if edge.source == edge.target:
            routes.append(None)
        elif ahead:
            points = [(right[source], start)]
            for column in range(source + 1, target):
                y = heights[lanes[edge.source, column]]
                points += [(left[column], y), (right[column], y)]
            points.append((left[target], end))
            (x1, y1), (x2, y2) = points[-2:]
            routes.append(Route(points, ((x1 + x2) / 2, (y1 + y2) / 2)))
        else:
            # cada rodeo, por su propio carril
            away = 12. + 5. * (backwards % 5)
            above = top - 26. - 18. * backwards
            backwards += 1
            x1, x2 = right[source] + away, left[target] - away
            routes.append(Route(
                [(x1, start), (x1, above), (x2, above), (x2, end)],
                ((x1 + x2) / 2, above), back=True))
    return positions, routes


def _columns(graph, sizes, layer, parents, children):
    """Reparte las capas en columnas; da también la primera de cada capa."""
    layers = [[] for _ in range(max(layer) + 1)]
    for index, number in enumerate(layer):
        layers[number].append(index)
    _order(layers, parents, children)
    width = max(w for w, _ in sizes)
    height = max(h for _, h in sizes)
    # filas por columna para que la capa mayor quede algo apaisada
    rows = max(12, math.ceil(math.sqrt(
        max(map(len, layers)) * (width + MIN_GAP_X) / (1.5 * (height + GAP_Y)))))
    columns, first_of_layer = [], set()
    for nodes in layers:
        first_of_layer.add(len(columns))
        # columnas parejas: 13 nodos son 7 y 6, no 12 y 1
        parts = -(-len(nodes) // rows)
        for part in range(parts):
            columns.append(nodes[part * len(nodes) // parts:
                                 (part + 1) * len(nodes) // parts])
    return columns, first_of_layer


def _order(columns, parents, children):
    """Pone cada nodo cerca de la media de sus vecinos, para cruzar menos
    aristas."""
    rank = {}

    def update(nodes):
        for i, node in enumerate(nodes):
            rank[node] = (i + 0.5) / len(nodes)

    for nodes in columns:
        update(nodes)
    for sweep in range(4):
        side = children if sweep % 2 else parents
        for nodes in reversed(columns) if sweep % 2 else columns:
            average = {n: sum(rank[v] for v in side[n]) / len(side[n])
                       if side[n] else rank[n] for n in nodes}
            nodes.sort(key=average.__getitem__)
            update(nodes)


def _heights(columns, parents, children, sizes, count):
    """Altura de cada nodo y hueco: cerca de la de sus vecinos, sin cambiar el
    orden de la columna ni juntarlos de más."""
    def space(upper, lower):
        gap = GAP_Y if upper < count and lower < count else LANE_GAP
        return gap + (sizes[upper][1] + sizes[lower][1]) / 2

    heights = {}
    for nodes in columns:
        y = 0.
        for i, node in enumerate(nodes):
            y += space(nodes[i - 1], node) if i else 0.
            heights[node] = y
        for node in nodes:
            heights[node] -= y / 2
    # según las variables de las que dependen, según las que alimentan y otra vez
    # según las primeras
    for side, other, order in ((parents, children, columns),
                               (children, parents, columns[::-1]),
                               (parents, children, columns[1:])):
        for nodes in order:
            _place(nodes, side, other, heights, space)
    return heights


def _place(nodes, side, other, heights, space):
    """Coloca una columna lo más cerca posible (en mínimos cuadrados) de la
    altura media de los vecinos de cada nodo.

    Descontada la separación obligatoria, basta con que las alturas no bajen:
    es una regresión isotónica, que junta en bloques los que se estorban."""
    blocks, offsets, offset = [], [], 0.
    for i, node in enumerate(nodes):
        offset += space(nodes[i - 1], node) if i else 0.
        offsets.append(offset)
        near = side[node] or other[node] or [node]
        blocks.append([sum(heights[v] for v in near) / len(near) - offset, 1])
        while len(blocks) > 1 and blocks[-2][0] > blocks[-1][0]:
            mean, size = blocks.pop()
            blocks[-1][0] = (blocks[-1][0] * blocks[-1][1] + mean * size) \
                / (blocks[-1][1] + size)
            blocks[-1][1] += size
    placed = [mean for mean, size in blocks for _ in range(size)]
    for node, offset, y in zip(nodes, offsets, placed):
        heights[node] = y + offset
