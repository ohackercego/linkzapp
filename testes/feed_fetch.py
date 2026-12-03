import json, requests, websocket
abas = requests.get('http://127.0.0.1:9223/json/list', timeout=5).json()
aba_feed = next(a for a in abas if a.get('url','').startswith('https://www.linkedin.com/feed'))
ws = websocket.create_connection(aba_feed['webSocketDebuggerUrl'], timeout=90)
js = "(async () => {\n  const csrf = (document.cookie.match(/JSESSIONID=([^;]+)/) || [])[1] || \"\";\n  const r = await fetch(\"https://www.linkedin.com/voyager/api/feed?modulesToSummarize=NETSHARES&count=10&start=0\", {\n    credentials: \"include\",\n    headers: { \"accept\": \"application/vnd.linkedin.normalized+json+2.1\",\n               \"csrf-token\": csrf,\n               \"x-restli-protocol-version\": \"2.0.0\" }\n  });\n  const texto = await r.text();\n  return JSON.stringify({ status: r.status, tamanho: texto.length, inicio: texto.slice(0, 250) });\n})()"
ws.send(json.dumps({'id': 1, 'method': 'Runtime.evaluate', 'params': {'expression': js, 'awaitPromise': True, 'returnByValue': True}}))
resp = json.loads(ws.recv())
print('FEED:', resp.get('result', {}).get('result', {}).get('value', '')[:500])
ws.close()
