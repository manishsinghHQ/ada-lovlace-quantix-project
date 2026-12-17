# Quantix (local AI, no API key)
1. Install Ollama (https://ollama.com), then: `ollama pull llama3.2`
2. `pip install -r requirements.txt`
3. `streamlit run app.py`

Example: PC1 links to PC2 and PC3. PC2 and PC3 both link to PC4. Stop PC1 reaching PC4.

## Laptop + phone app
Laptop (server): set QUANTIX_KEY, then `uvicorn server:api --host 0.0.0.0 --port 8000`
Laptop (app): `cd client`, `pip install flet`, `flet run main.py`
Build (from client/): `flet build windows` (on Windows), `flet build apk` (Android)
Phone: use http://<laptop-IP>:8000 on the same Wi-Fi.
Plain HTTP: use only on a trusted network.

## Website
Run the server, then open http://127.0.0.1:8000
