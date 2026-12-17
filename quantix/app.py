import json
import requests
import streamlit as st
from llm import understand
from solve import solve

st.title("Quantix: Intent to Circuit")
text = st.text_area("Describe your problem in plain English")
if st.button("1. Understand"):
    try:
        st.session_state.draft = json.dumps(understand(text), indent=2)
    except requests.RequestException:
        st.error("Ollama is not reachable. Start it and run: ollama pull llama3.2")
    except ValueError:
        st.error("The model gave an unreadable answer. Try again.")

if "draft" in st.session_state:
    draft = st.text_area("2. Check and correct this before running", key="draft", height=260)
    if st.button("3. Confirm and solve"):
        try:
            r = solve(json.loads(draft))
        except (ValueError, TypeError, PermissionError) as e:
            st.error(str(e))
        else:
            if "cut" in r:
                st.success(f"Remove {len(r['cut'])} link(s)")
                st.table([{"from": a, "to": b} for a, b in r["cut"]])
            else:
                st.code(str(r["circuit"].draw("text", fold=100)), language=None)
                st.bar_chart(dict(list(r["ideal"].items())[:8]))
                st.download_button("Download OpenQASM 3", r["qasm"], "circuit.qasm")
