"""Quantix prototype: Parser -> Synthesizer -> Governance."""
import hashlib, json, math, re, datetime
from typing import Literal
import numpy as np
from pydantic import BaseModel, Field, model_validator
from qiskit import QuantumCircuit, transpile, qasm3
from qiskit.quantum_info import Statevector
from qiskit_aer import AerSimulator
from qiskit_aer.noise import NoiseModel, depolarizing_error

BASIS = ["rz", "sx", "x", "cx"]
POLICY = {"max_qubits": 10, "max_shots": 8192}

class Intent(BaseModel):
    algorithm: Literal["grover", "qaoa"]
    qubits: int = Field(ge=2)
    target: str | None = None                  # Grover marked state
    edges: list[tuple[int, int]] | None = None # Max-Cut graph
    shots: int = Field(1024, gt=0)

    @model_validator(mode="after")
    def check(self):
        if self.target and (len(self.target) != self.qubits or set(self.target) - {"0", "1"}):
            raise ValueError(f"Target must be {self.qubits} bits of 0/1.")
        for a, b in self.edges or []:
            if a == b or max(a, b) >= self.qubits:
                raise ValueError(f"Bad edge {a}-{b}; nodes are 0 to {self.qubits - 1}.")
        return self

class Clarify(Exception):
    pass

# Module 1: rule-based parser (swap in an LLM here; Intent stays the contract)
def parse(text: str) -> Intent:
    if text.strip().startswith("{"):
        return Intent.model_validate_json(text)
    t = text.lower()
    algo = "grover" if re.search(r"grover|search", t) else \
           "qaoa" if re.search(r"qaoa|max[- ]?cut", t) else None
    if not algo:
        raise Clarify("Which algorithm: Grover (search) or QAOA (Max-Cut)?")
    q = re.search(r"(\d+)[- ]*(?:qubits?|nodes?)", t)
    if not q:
        raise Clarify("How many qubits (or graph nodes)?")
    s = re.search(r"(\d+)\s*shots", t)
    target = re.search(r"(?:find|state|target)\s+([01]{2,})\b", t)
    edges = [(int(a), int(b)) for a, b in re.findall(r"(\d+)\s*-\s*(\d+)", t)]
    return Intent(algorithm=algo, qubits=int(q[1]), shots=int(s[1]) if s else 1024,
                  target=target[1] if target else None, edges=edges or None)

# Module 2: templates
def grover(i: Intent) -> QuantumCircuit:
    n, target = i.qubits, i.target or "1" * i.qubits
    qc = QuantumCircuit(n)
    def flip_phase():
        qc.h(n - 1); qc.mcx(list(range(n - 1)), n - 1); qc.h(n - 1)
    qc.h(range(n))
    zeros = [k for k, bit in enumerate(reversed(target)) if bit == "0"]
    rounds = max(1, math.floor(math.pi / (4 * math.asin(2 ** (-n / 2)))))
    for _ in range(rounds):
        if zeros: qc.x(zeros)
        flip_phase()
        if zeros: qc.x(zeros)
        qc.h(range(n)); qc.x(range(n)); flip_phase(); qc.x(range(n)); qc.h(range(n))
    return qc

def cut_size(bits: str, edges) -> int:
    b = bits[::-1]
    return sum(b[u] != b[v] for u, v in edges)

def qaoa(i: Intent) -> QuantumCircuit:
    n = i.qubits
    edges = i.edges or sorted({tuple(sorted((k, (k + 1) % n))) for k in range(n)})
    def build(g, b):
        qc = QuantumCircuit(n)
        qc.h(range(n))
        for u, v in edges: qc.rzz(g, u, v)
        qc.rx(2 * b, range(n))
        return qc
    def score(p):
        probs = Statevector(build(*p)).probabilities_dict()
        return sum(pr * cut_size(s, edges) for s, pr in probs.items())
    grid = [(g, b) for g in np.linspace(0, math.pi, 25) for b in np.linspace(0, math.pi, 25)]
    return build(*max(grid, key=score))

def metrics(qc):
    ops = qc.count_ops()
    return {"depth": qc.depth(), "gates": sum(ops.values()), "cx": ops.get("cx", 0)}

def simulate(qc, shots, noisy):
    nm = None
    if noisy:  # illustrative error rates, not a real device
        nm = NoiseModel()
        nm.add_all_qubit_quantum_error(depolarizing_error(0.001, 1), ["sx", "x"])
        nm.add_all_qubit_quantum_error(depolarizing_error(0.01, 2), ["cx"])
    m = qc.copy(); m.measure_all()
    counts = AerSimulator(noise_model=nm).run(m, shots=shots, seed_simulator=42).result().get_counts()
    return dict(sorted(counts.items(), key=lambda kv: -kv[1]))

# Module 3: governance
def run(text: str, log="audit.log") -> dict:
    intent = parse(text)
    if intent.qubits > POLICY["max_qubits"] or intent.shots > POLICY["max_shots"]:
        _audit(log, {"status": "rejected", "intent": intent.model_dump()})
        raise PermissionError(f"Blocked by policy: {POLICY}")
    raw = (grover if intent.algorithm == "grover" else qaoa)(intent)
    before = transpile(raw, basis_gates=BASIS, optimization_level=0)
    after = transpile(raw, basis_gates=BASIS, optimization_level=3, seed_transpiler=42)
    qasm = qasm3.dumps(after)
    digest = hashlib.sha256((intent.model_dump_json() + qasm).encode()).hexdigest()
    _audit(log, {"status": "ok", "intent": intent.model_dump(), "hash": digest})
    return {"intent": intent.model_dump(), "circuit": raw, "qasm": qasm, "hash": digest,
            "before": metrics(before), "after": metrics(after),
            "ideal": simulate(after, intent.shots, False),
            "noisy": simulate(after, intent.shots, True)}

def _audit(path, record):
    record["time"] = datetime.datetime.now(datetime.timezone.utc).isoformat()
    with open(path, "a") as f:
        f.write(json.dumps(record) + "\n")
