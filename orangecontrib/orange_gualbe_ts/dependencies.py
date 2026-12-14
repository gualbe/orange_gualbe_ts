# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Gualberto Asencio Cortés
# Part of orange_gualbe_ts. See the LICENSE and NOTICE files for details.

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


def layout(graph, sizes, *, gap_x=110., gap_y=14.):
    """Coloca el grafo de izquierda (originales) a derecha.

    `sizes` son los (ancho, alto) de los nodos. Devuelve el centro de cada nodo
    y los puntos de paso de cada arista: las que se saltan capas tienen un
    hueco reservado en las intermedias. Una capa con muchos nodos ocupa varias
    columnas.
    """
    bends = [[] for _ in graph.edges]
    if not graph.nodes:
        return [], bends
    parents, children = graph.neighbours()
    layer = _layers(parents, children)
    layers = [[] for _ in range(max(layer) + 1)]
    for index, number in enumerate(layer):
        layers[number].append(index)

    width = max(w for w, _ in sizes)
    height = max(h for _, h in sizes)
    largest = max(map(len, layers))
    # filas por columna para que la capa mayor quede algo apaisada
    rows = max(12, math.ceil(math.sqrt(
        largest * (width + 30) / (1.5 * (height + gap_y)))))

    sizes = list(sizes)
    through = {}        # nodo ficticio -> arista
    if largest <= rows:
        for number, edge in enumerate(graph.edges):
            first, last = layer[edge.source], layer[edge.target]
            if last - first < 2:
                continue
            children[edge.source].remove(edge.target)
            parents[edge.target].remove(edge.source)
            previous = edge.source
            for middle in range(first + 1, last):
                index = len(sizes)
                through[index] = number
                sizes.append((0., height / 2))
                layers[middle].append(index)
                parents.append([previous])
                children.append([])
                children[previous].append(index)
                previous = index
            children[previous].append(edge.target)
            parents[edge.target].append(previous)
        rows = max(map(len, layers))

    _order(layers, parents, children)

    positions = [None] * len(sizes)
    x = 0.
    for nodes in layers:
        for start in range(0, len(nodes), rows):
            column = nodes[start:start + rows]
            column_width = max(sizes[n][0] for n in column)
            if start:
                x += 30
            total = sum(sizes[n][1] + gap_y for n in column) - gap_y
            y = -total / 2
            for node in column:
                if node in through:
                    sizes[node] = column_width, sizes[node][1]
                positions[node] = (x + column_width / 2, y + sizes[node][1] / 2)
                y += sizes[node][1] + gap_y
            x += column_width
        x += gap_x

    _align(layers, rows, parents, children, positions, sizes, gap_y)
    for node, number in through.items():
        x, y = positions[node]
        half = sizes[node][0] / 2
        bends[number] += [(x - half, y), (x + half, y)]
    return positions[:len(graph.nodes)], bends


def _order(layers, parents, children):
    """Pone cada nodo cerca de la media de sus vecinos, para cruzar menos
    aristas."""
    rank = {}

    def update(nodes):
        for i, node in enumerate(nodes):
            rank[node] = i / len(nodes)

    for nodes in layers:
        update(nodes)
    for sweep in range(4):
        side = children if sweep % 2 else parents
        for nodes in reversed(layers) if sweep % 2 else layers:
            average = {n: sum(rank[v] for v in side[n]) / len(side[n])
                       if side[n] else rank[n] for n in nodes}
            nodes.sort(key=average.__getitem__)
            update(nodes)


def _align(layers, rows, parents, children, positions, sizes, gap_y):
    """Acerca las capas de una sola columna a la altura de sus vecinos, sin
    cambiar el orden ni solapar nodos."""
    for number in [*range(1, len(layers)), *range(len(layers) - 2, -1, -1)]:
        nodes = layers[number]
        if len(nodes) > rows:
            continue
        wanted, placed = [], []
        for node in nodes:
            near = number and parents[node] or children[node] or [node]
            wanted.append(sum(positions[v][1] for v in near) / len(near))
        for i, (node, y) in enumerate(zip(nodes, wanted)):
            if i:
                y = max(y, placed[-1] + gap_y
                        + (sizes[nodes[i - 1]][1] + sizes[node][1]) / 2)
            placed.append(y)
        shift = (sum(wanted) - sum(placed)) / len(nodes)
        for node, y in zip(nodes, placed):
            positions[node] = (positions[node][0], y + shift)
