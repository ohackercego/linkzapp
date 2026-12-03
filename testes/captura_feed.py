import json, requests, websocket, time
abas = requests.get('http://127.0.0.1:9223/json/list', timeout=5).json()
aba_feed = next(a for a in abas if a.get('url','').startswith('https://www.linkedin.com/feed'))
ws = websocket.create_connection(aba_feed['webSocketDebuggerUrl'], timeout=90)
js = "(async () => {\n  // interceptar a pr\u00f3xima chamada graphql do feed:\n  return new Promise((resolver) => {\n    const orig = window.fetch;\n    window.__capturadas = [];\n    window.fetch = function(...args) {\n      const url = typeof args[0] === \"string\" ? args[0] : args[0].url;\n      if (url.includes(\"/graphql\") && url.includes(\"queryId=\")) {\n        window.__capturadas.push(url);\n      }\n      return orig.apply(this, args);\n    };\n    // rolar o feed para disparar as chamadas:\n    window.scrollTo(0, document.body.scrollHeight);\n    setTimeout(() => resolver(JSON.stringify({ capturadas: window.__capturadas.slice(0, 5) })), 6000);\n  });\n})()"
ws.send(json.dumps({'id': 1, 'method': 'Runtime.evaluate', 'params': {'expression': js, 'awaitPromise': True, 'returnByValue': True}}))
resp = json.loads(ws.recv())
print('CAPTURADAS:', resp.get('result', {}).get('result', {}).get('value', '')[:800])
ws.close()
