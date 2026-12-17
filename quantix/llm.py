"""Plain English -> JSON using a local Ollama model (no API key)."""
import json, requests

URL, MODEL = "http://localhost:11434/api/generate", "llama3.2"
PROMPT = """Extract a problem from the request. Reply with JSON only:
{"algorithm": "grover"|"qaoa"|"mincut"|null, "qubits": int|null, "target": str|null,
 "edges": [[int,int]]|null, "links": [[str,str]]|null, "from": str|null, "to": str|null}
grover = find a known bit string. qaoa = unweighted Max-Cut, nodes numbered from 0.
mincut = fewest two-way links to remove to separate two places.
Use null for anything not stated. Never invent. Unsupported: algorithm null.
Request: """

def understand(text: str) -> dict:
    r = requests.post(URL, json={"model": MODEL, "prompt": PROMPT + json.dumps(text),
                      "format": "json", "stream": False, "options": {"temperature": 0}},
                      timeout=120)
    r.raise_for_status()
    return json.loads(r.json()["response"])
