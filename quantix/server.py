"""Runs on the laptop: the app (laptop or phone) calls this."""
import os
import requests
from fastapi import FastAPI, Header, HTTPException
from llm import understand
from solve import solve

api = FastAPI()
KEY = os.environ.get("QUANTIX_KEY", "change-me")

def check(key):
    if key != KEY:
        raise HTTPException(401, "Wrong access key.")

@api.post("/understand")
def read(body: dict, x_key: str = Header("")):
    check(x_key)
    try:
        return understand(str(body.get("text", "")))
    except (requests.RequestException, ValueError):
        raise HTTPException(503, "Local AI failed. Is Ollama running?")

@api.post("/solve")
def answer(body: dict, x_key: str = Header("")):
    check(x_key)
    try:
        r = solve(body)
    except (ValueError, TypeError, PermissionError) as e:
        raise HTTPException(400, str(e))
    if "cut" in r:
        lines = [f"{a} - {b}" for a, b in r["cut"]]
        return {"text": f"Remove {len(lines)} link(s)\n" + "\n".join(lines)}
    top = list(r["ideal"].items())[:5]
    total = sum(r["ideal"].values())
    return {"text": "Top simulated results\n" + "\n".join(f"{s}: {c / total:.1%}" for s, c in top)
            + "\n\n" + str(r["circuit"].draw("text", fold=60))}

# The website (keep this last so the API routes above take priority)
from pathlib import Path
from fastapi.staticfiles import StaticFiles
api.mount("/", StaticFiles(directory=Path(__file__).parent / "static", html=True))
