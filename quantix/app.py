"""Quantix for Streamlit Cloud: plain English through the Gemini API."""
import json, math, re
import networkx as nx
import numpy as np
import requests
import streamlit as st

class Circuit:
    """Tiny state-vector simulator: ops are (gate, target, controls)."""
    def __init__(self, n):
        self.n, self.ops = n, []

    def add(self, gate, t, controls=()):
        self.ops.append((gate, t, tuple(controls)))

MATRIX = {"h": np.array([[1, 1], [1, -1]]) / 2 ** 0.5, "x": np.array([[0, 1], [1, 0]]),
          "y": np.array([[0, -1j], [1j, 0]]), "z": np.diag([1, -1]),
          "s": np.diag([1, 1j]), "t": np.diag([1, np.exp(0.25j * np.pi)])}

def probabilities(qc):
    state = np.zeros(2 ** qc.n, complex)
    state[0] = 1
    for g, t, ctrl in qc.ops:
        for i in range(2 ** qc.n):
            if not i >> t & 1 and all(i >> c & 1 for c in ctrl):
                j = i | 1 << t
                state[[i, j]] = MATRIX[g] @ state[[i, j]]
    return {format(i, f"0{qc.n}b"): float(abs(v) ** 2) for i, v in enumerate(state) if abs(v) > 1e-6}

def draw(qc):
    rows = [f"q{q}: " for q in range(qc.n)]
    for g, t, ctrl in qc.ops[:30]:
        for q in range(qc.n):
            rows[q] += f"-[{g.upper()}]" if q == t else "- * " if q in ctrl else "----"
    more = f"\n(first 30 of {len(qc.ops)} gates)" if len(qc.ops) > 30 else ""
    return "\n".join(rows) + more

def qasm(qc):
    lines = ["OPENQASM 3.0;", 'include "stdgates.inc";', f"qubit[{qc.n}] q;", f"bit[{qc.n}] c;"]
    for g, t, ctrl in qc.ops:
        mod = f"ctrl({len(ctrl)}) @ " if ctrl else ""
        lines.append(mod + g + " " + ", ".join(f"q[{q}]" for q in (*ctrl, t)) + ";")
    return "\n".join(lines + ["c = measure q;"])

def grover(n, target):
    qc = Circuit(n)
    def each(g, qubits=range(n)):
        for q in qubits:
            qc.add(g, q)
    def flip():
        qc.add("z", n - 1, range(n - 1))
    each("h")
    zeros = [k for k, bit in enumerate(reversed(target)) if bit == "0"]
    for _ in range(max(1, math.floor(math.pi / (4 * math.asin(2 ** (-n / 2)))))):
        each("x", zeros); flip(); each("x", zeros)
        each("h"); each("x"); flip(); each("x"); each("h")
    return qc

def show(qc):
    st.code(draw(qc), language=None)
    top = sorted(probabilities(qc).items(), key=lambda kv: -kv[1])[:8]
    st.subheader("Measurement probabilities (ideal)")
    st.markdown("\n".join(f"- `{k}`: {v:.1%}" for k, v in top))
    st.download_button("Download OpenQASM 3", qasm(qc), "circuit.qasm")

MODEL = "gemini-3.5-flash-lite"
PROMPT = """You read a problem in plain English. Reply with JSON only:
{"task":"gates"|"grover"|"mincut"|"other","qubits":int,"ops":[[gate,target,[controls]]],
"target":"bits","links":[[a,b]],"from":a,"to":b,"answer":"text"}
gates: quantum gate steps; gate is h,x,y,z,s or t; CNOT is ["x",target,[control]].
grover: find a known bit string. mincut: fewest two-way links to remove to separate two places.
Never invent missing data: use task "other" and ask for it in answer.
For any other question use task "other" and answer it briefly and honestly.
Problem: """

def ai(text):
    r = requests.post(
        f"https://generativelanguage.googleapis.com/v1beta/models/{MODEL}:generateContent",
        headers={"x-goog-api-key": st.secrets["GEMINI_API_KEY"]},
        json={"contents": [{"parts": [{"text": PROMPT + text}]}],
              "generationConfig": {"responseMimeType": "application/json"}}, timeout=60)
    r.raise_for_status()
    return json.loads(r.json()["candidates"][0]["content"]["parts"][0]["text"])

def solve(d):
    task = d.get("task")
    if task == "gates":
        n = int(d["qubits"])
        if not 1 <= n <= 10 or not d["ops"] or len(d["ops"]) > 200:
            raise ValueError("Use 1 to 10 qubits and up to 200 gates.")
        qc = Circuit(n)
        for g, t, ctrl in d["ops"]:
            g = g.lower()
            if g not in MATRIX or not all(0 <= q < n for q in [t, *ctrl]) or t in ctrl:
                raise ValueError("That circuit has a gate I cannot run.")
            qc.add(g, t, ctrl)
        show(qc)
    elif task == "grover":
        n, target = int(d["qubits"]), str(d.get("target") or "")
        if not 2 <= n <= 10 or len(target) != n or set(target) - {"0", "1"}:
            raise ValueError("Give 2 to 10 qubits and a target with that many bits.")
        show(grover(n, target))
    elif task == "mincut":
        G = nx.Graph([(str(x), str(y)) for x, y in d["links"]])
        a, b = str(d["from"]), str(d["to"])
        if a == b or a not in G or b not in G:
            raise ValueError("Give two different places that appear in the links.")
        cut = sorted(nx.minimum_edge_cut(G, a, b)) if nx.has_path(G, a, b) else []
        st.success(f"Remove {len(cut)} link(s)")
        st.markdown("\n".join(f"- {x} to {y}" for x, y in cut))
    else:
        st.info("AI answer (not calculated or verified by the app)")
        st.write(str(d.get("answer") or "Please give more detail."))

st.title("Quantum Copilot: Intent to Circuit")
text = st.text_area("Describe your problem in plain English", height=200)
if st.button("Get answer") and text.strip():
    try:
        d = ai(text)
        solve(d)
        with st.expander("How your request was understood"):
            st.json(d)
    except KeyError as e:
        st.error("Add GEMINI_API_KEY in the app's Secrets." if "GEMINI" in str(e) or "secret" in str(e).lower()
                 else "Some details are missing. Please rephrase.")
    except FileNotFoundError:
        st.error("Add GEMINI_API_KEY in the app's Secrets.")
    except requests.RequestException as e:
        code = getattr(e.response, "status_code", "no connection")
        st.error(f"The AI service failed ({code}). Check the key, or wait and retry.")
    except (ValueError, TypeError, AttributeError):
        st.error("I could not turn that into a valid problem. Please rephrase.")
