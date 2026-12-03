import json, requests, websocket, time
abas = requests.get('http://127.0.0.1:9223/json/list', timeout=5).json()
aba_feed = next(a for a in abas if a.get('url','').startswith('https://www.linkedin.com/feed'))
ws = websocket.create_connection(aba_feed['webSocketDebuggerUrl'], timeout=90)
pre = "window.__chamadas_feed = [];\nconst origFetch = window.fetch;\nwindow.fetch = function(...args) {\n  try {\n    const url = typeof args[0] === 'string' ? args[0] : (args[0] && args[0].url) || '';\n    if (url.includes('graphql') || url.includes('feed')) window.__chamadas_feed.push('FETCH: ' + url);\n  } catch (_) {}\n  return origFetch.apply(this, args);\n};\nconst origOpen = XMLHttpRequest.prototype.open;\nXMLHttpRequest.prototype.open = function(metodo, url) {\n  try { if (String(url).includes('graphql') || String(url).includes('feed')) window.__chamadas_feed.push('XHR: ' + url); } catch (_) {}\n  return origOpen.apply(this, arguments);\n};"
ws.send(json.dumps({'id': 1, 'method': 'Page.addScriptToEvaluateOnNewDocument', 'params': {'source': pre}}))
ws.recv()
ws.send(json.dumps({'id': 2, 'method': 'Page.reload', 'params': {}}))
ws.recv()
time.sleep(15)
ws.send(json.dumps({'id': 3, 'method': 'Runtime.evaluate', 'params': {'expression': 'JSON.stringify((window.__chamadas_feed||[]).slice(0,6))', 'returnByValue': True}}))
resp = json.loads(ws.recv())
print('CHAMADAS:', resp.get('result', {}).get('result', {}).get('value', '')[:1200])
ws.close()
