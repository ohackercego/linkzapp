
import json, requests, time, websocket
abas = requests.get("http://127.0.0.1:9223/json/list", timeout=5).json()
aba = next((a for a in abas if a.get("type") == "page"), None)
ws = websocket.create_connection(aba["webSocketDebuggerUrl"], timeout=60)
ws.send(json.dumps({"id": 1, "method": "Page.navigate",
    "params": {"url": "https://www.linkedin.com/feed/"}}))
print("nav:", ws.recv()[:120])
time.sleep(12)
ws.send(json.dumps({"id": 2, "method": "Runtime.evaluate",
    "params": {"expression": "JSON.stringify({t: document.title, u: location.href.slice(0,60), c: (document.body||{innerText:''}).innerText.slice(0,120)})"}}))
resp = json.loads(ws.recv())
val = resp.get("result", {}).get("result", {}).get("value", "")
print("estado:", val)
ws.close()
