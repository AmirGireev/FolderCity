# Finds circular imports and computes the blast radius of each file.
from __future__ import annotations

import networkx as nx


def find_cycles(graph: nx.DiGraph) -> list[list[str]]:
    cycles = [sorted(component) for component in nx.strongly_connected_components(graph) if len(component) > 1]
    return sorted(cycles, key=lambda component: component[0])


def blast_radius(graph: nx.DiGraph) -> dict[str, int]:
    return {node: len(nx.ancestors(graph, node)) for node in graph.nodes}
