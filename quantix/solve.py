"""Rule checks on the model's JSON, then the right solver."""
import json
import networkx as nx
from engine import run

def solve(d: dict) -> dict:
    algo = d.get("algorithm")
    if algo == "mincut":
        links, a, b = d.get("links"), d.get("from"), d.get("to")
        if not links or not a or not b:
            raise ValueError("Please give the links and both endpoints.")
        G = nx.Graph([tuple(map(str, e)) for e in links])
        a, b = str(a), str(b)
        if a == b or a not in G or b not in G:
            raise ValueError("Endpoints must be two different places in the links.")
        return {"cut": sorted(nx.minimum_edge_cut(G, a, b)) if nx.has_path(G, a, b) else []}
    if algo in ("grover", "qaoa"):
        if not d.get("qubits"):
            raise ValueError("How many qubits or graph nodes?")
        keys = ("algorithm", "qubits", "target", "edges")
        return run(json.dumps({k: d[k] for k in keys if d.get(k) is not None}))
    raise ValueError("Unsupported. I handle Grover, Max-Cut and minimum cut.")
