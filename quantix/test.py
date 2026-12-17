import llm
from solve import solve
from streamlit.testing.v1 import AppTest
fake = {"algorithm": "mincut", "links": [["PC1","PC2"],["PC1","PC3"],["PC2","PC4"],["PC3","PC4"]], "from": "PC1", "to": "PC4"}
assert len(solve(fake)["cut"]) == 2
assert next(iter(solve({"algorithm": "grover", "qubits": 3, "target": "101"})["ideal"])) == "101"
for bad in [{"algorithm": None}, {"algorithm": "mincut"}, {"algorithm": "qaoa"}]:
    try: solve(bad); raise SystemExit("no error")
    except ValueError: pass
llm.understand = lambda t: fake          # stand-in for Ollama
at = AppTest.from_file("app.py", default_timeout=60).run()
at.button[0].click().run(); at.button[1].click().run()
assert not at.exception and at.success[0].value == "Remove 2 link(s)"
print("ALL PASS")
