# Tests circular imports and the blast radius.
import networkx as nx
from app.analysis.graph import build_import_graph
from app.analysis.metrics import blast_radius, find_cycles
from app.scan.model import ScanFile


def scan_file(path: str, content: str) -> ScanFile:
    return ScanFile(path=path, size=len(content), content=content, omitted=None, isEmpty=not content.strip())


def graph_of(files: dict[str, str]) -> nx.DiGraph:
    return build_import_graph([scan_file(p, c) for p, c in files.items()])


def test_circular_imports_are_found_as_groups():
    graph = graph_of({
        "a.py": "import b\n", "b.py": "import c\n", "c.py": "import a\n",
        "x.py": "import y\n", "y.py": "import x\n",
        "free.py": "import a\n",
    })  # fmt: skip
    assert find_cycles(graph) == [["a.py", "b.py", "c.py"], ["x.py", "y.py"]]


def test_a_chain_without_a_loop_has_no_cycle():
    assert find_cycles(graph_of({"a.py": "import b\n", "b.py": "import c\n", "c.py": ""})) == []


def test_the_blast_radius_counts_direct_and_indirect_importers():
    graph = graph_of({"app.py": "import service\n", "service.py": "import db\n", "other.py": "import db\n", "db.py": ""})
    assert blast_radius(graph) == {"app.py": 0, "service.py": 1, "other.py": 0, "db.py": 3}


def test_the_blast_radius_handles_cycles():
    graph = graph_of({"a.py": "import b\n", "b.py": "import a\n", "c.py": "import a\n"})
    assert blast_radius(graph)["a.py"] == 2
    assert blast_radius(graph)["b.py"] == 2
