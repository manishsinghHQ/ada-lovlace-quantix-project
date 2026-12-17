import json
import urllib.error, urllib.request
import flet as ft

def main(page: ft.Page):
    page.title, page.scroll, page.padding = "Quantix", ft.ScrollMode.AUTO, 20
    server = ft.TextField(label="Server address", value="http://127.0.0.1:8000")
    key = ft.TextField(label="Access key", password=True)
    problem = ft.TextField(label="Describe your problem", multiline=True, min_lines=3)
    draft = ft.TextField(label="Check and correct before solving", multiline=True, visible=False)
    result = ft.Text(selectable=True, font_family="monospace")

    def call(path, body):
        req = urllib.request.Request(server.value.rstrip("/") + path, json.dumps(body).encode(),
                                     {"Content-Type": "application/json", "X-Key": key.value})
        try:
            with urllib.request.urlopen(req, timeout=130) as r:
                return json.load(r)
        except urllib.error.HTTPError as e:
            result.value = json.load(e).get("detail", "Server error")
        except (OSError, ValueError):
            result.value = "Cannot reach the server. Check the address and Wi-Fi."

    def read(e):
        result.value, draft.visible, confirm.visible = "", False, False
        data = call("/understand", {"text": problem.value})
        if data is not None:
            draft.value = json.dumps(data, indent=2)
            draft.visible = confirm.visible = True
        page.update()

    def run(e):
        try:
            data = call("/solve", json.loads(draft.value))
            if data:
                result.value = data["text"]
        except ValueError:
            result.value = "The details are not valid JSON."
        page.update()

    confirm = ft.FilledButton("Confirm and solve", on_click=run, visible=False)
    page.add(ft.SafeArea(ft.Column([ft.Text("Quantix", size=28, weight=ft.FontWeight.BOLD),
             server, key, problem, ft.FilledButton("Understand", on_click=read),
             draft, confirm, result])))

ft.run(main)
