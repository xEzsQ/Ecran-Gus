import html
import json
import os
import random
import threading
import time
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

ADMIN_PASSWORD = os.environ.get("MININET_ADMIN_PASS", "admin123")
PORT = int(os.environ.get("MININET_PORT", "8080"))  # Mets 80 si tu gères CAP_NET_BIND_SERVICE / root

lock = threading.Lock()
state = {
    "frozen": False,
    "troll_flip": False,
    "alert": "",
    "stocks": {
        "PI-CORP": {"price": 124.50, "history": [120, 121.5, 123, 122.8, 124.5]},
        "GUS-COIN": {"price": 42.00, "history": [40, 41.2, 43.5, 41.8, 42.0]},
        "WIFI-SA": {"price": 88.90, "history": [90, 89.5, 87.2, 88.1, 88.9]},
    },
}


def market_loop():
    while True:
        time.sleep(1.0)
        with lock:
            if not state["frozen"]:
                for data in state["stocks"].values():
                    delta = random.uniform(-1.5, 1.5)
                    data["price"] = max(0.01, round(data["price"] + delta, 2))
                    data["history"].append(data["price"])
                    if len(data["history"]) > 40:
                        data["history"].pop(0)


HTML_INDEX = """<!DOCTYPE html>
<html lang="fr">
<head>
<meta charset="utf-8">
<title>MiniNet Search</title>
<style>
  body { background:#0b0f14; color:#e6edf3; font-family:monospace; display:flex; flex-direction:column; align-items:center; justify-content:center; min-height:100vh; margin:0; padding:16px; box-sizing:border-box; }
  h1 { color:#00ff88; letter-spacing:3px; font-size:2.5rem; margin-bottom:20px; }
  form { display:flex; gap:10px; width:100%; max-width:500px; }
  input { flex:1; padding:12px 16px; border-radius:8px; border:1px solid #00ff88; background:#111821; color:#fff; font-family:monospace; font-size:1rem; }
  button { padding:12px 20px; border-radius:8px; border:none; background:#00ff88; color:#000; font-weight:bold; cursor:pointer; font-family:monospace; }
  .hint { margin-top:16px; color:#6e7681; font-size:0.85rem; }
  .res { margin-top:25px; max-width:500px; width:100%; background:#111821; padding:15px; border-radius:8px; border:1px solid #22303c; }
  a { color:#00ff88; }
</style>
</head>
<body>
  <h1>MININET</h1>
  <form action="/" method="get">
    <input type="text" name="q" placeholder="Rechercher sur le mini-internet (ex: bourse)..." autofocus value="__QUERY__">
    <button type="submit">GO</button>
  </form>
  <div class="hint">Astuce : cherche <b>bourse</b> • <a href="/admin">Admin</a></div>
  __RESULTS__
</body>
</html>"""

HTML_BOURSE = """<!DOCTYPE html>
<html lang="fr">
<head>
<meta charset="utf-8">
<title>MiniNet Bourse - LIVE</title>
<style>
  body { background:#0b0f14; color:#e6edf3; font-family:monospace; margin:0; padding:20px; transition:transform 0.4s; }
  body.flipped { transform: rotate(180deg); }
  .top { display:flex; justify-content:space-between; align-items:center; border-bottom:1px solid #22303c; padding-bottom:12px; }
  h1 { color:#00ff88; margin:0; font-size:1.5rem; }
  #alert { display:none; background:#ff2e4c; color:#fff; padding:12px; margin:15px 0; border-radius:8px; font-weight:bold; text-align:center; animation: blink 1s infinite; }
  @keyframes blink { 50% { opacity:0.6; } }
  .grid { display:grid; grid-template-columns: repeat(auto-fit, minmax(260px, 1fr)); gap:16px; margin-top:20px; }
  .card { background:#111821; border:1px solid #22303c; border-radius:10px; padding:15px; }
  .name { font-size:1.1rem; color:#8b949e; }
  .price { font-size:2rem; font-weight:bold; color:#00ff88; margin:6px 0; }
  canvas { width:100%; height:110px; background:#0b0f14; border-radius:6px; display:block; margin-top:8px; }
  button { margin-top:10px; width:100%; padding:8px; background:#1f6feb; color:#fff; border:none; border-radius:6px; cursor:pointer; font-family:monospace; font-weight:bold; }
  a { color:#8b949e; text-decoration:none; }
</style>
</head>
<body>
  <div class="top">
    <h1>BOURSE LIVE</h1>
    <a href="/">Retour recherche</a>
  </div>
  <div id="alert"></div>
  <div class="grid" id="grid"></div>
<script>
const grid = document.getElementById('grid');
const alertBox = document.getElementById('alert');
let cards = {};

function drawChart(canvas, hist) {
  const ctx = canvas.getContext('2d');
  const w = canvas.width = canvas.clientWidth;
  const h = canvas.height = canvas.clientHeight;
  ctx.clearRect(0, 0, w, h);
  if (hist.length < 2) return;
  const min = Math.min(...hist);
  const max = Math.max(...hist);
  const range = (max - min) || 1;
  const isUp = hist[hist.length - 1] >= hist[0];
  ctx.strokeStyle = isUp ? '#00ff88' : '#ff2e4c';
  ctx.lineWidth = 2.5;
  ctx.beginPath();
  hist.forEach((v, i) => {
    const x = (i / (hist.length - 1)) * (w - 10) + 5;
    const y = h - 10 - ((v - min) / range) * (h - 20);
    if (i === 0) ctx.moveTo(x, y); else ctx.lineTo(x, y);
  });
  ctx.stroke();
}

async function refresh() {
  try {
    const res = await fetch('/api/state');
    const data = await res.json();
    document.body.classList.toggle('flipped', !!data.troll_flip);
    if (data.alert) {
      alertBox.style.display = 'block';
      alertBox.textContent = 'ALERTE : ' + data.alert;
    } else {
      alertBox.style.display = 'none';
    }
    for (const [sym, info] of Object.entries(data.stocks)) {
      if (!cards[sym]) {
        const div = document.createElement('div');
        div.className = 'card';
        div.innerHTML = `<div class="name">${sym}</div><div class="price" id="p-${sym}"></div><canvas id="c-${sym}"></canvas><button onclick="alert('Ordre envoyé… mais le serveur a eu un fou rire.')">ACHETER 1 ACTION</button>`;
        grid.appendChild(div);
        cards[sym] = div;
      }
      const pEl = document.getElementById('p-' + sym);
      pEl.textContent = info.price.toFixed(2) + ' €';
      const up = info.history.length < 2 || info.price >= info.history[info.history.length - 2];
      pEl.style.color = up ? '#00ff88' : '#ff2e4c';
      drawChart(document.getElementById('c-' + sym), info.history);
    }
  } catch (e) {}
}
setInterval(refresh, 1000);
refresh();
</script>
</body>
</html>"""

HTML_ADMIN = """<!DOCTYPE html>
<html lang="fr">
<head>
<meta charset="utf-8">
<title>Admin Bourse & Troll</title>
<style>
  body { background:#0b0f14; color:#e6edf3; font-family:monospace; max-width:700px; margin:30px auto; padding:0 16px; }
  h1 { color:#ff2e4c; }
  .box { background:#111821; border:1px solid #22303c; border-radius:10px; padding:16px; margin-bottom:16px; }
  button { padding:8px 12px; margin:4px; border:none; border-radius:6px; cursor:pointer; font-family:monospace; font-weight:bold; }
  .up { background:#00ff88; color:#000; }
  .down { background:#ff2e4c; color:#fff; }
  .misc { background:#2f81f7; color:#fff; }
  input { padding:8px; background:#0b0f14; border:1px solid #30363d; color:#fff; border-radius:6px; font-family:monospace; }
  a { color:#00ff88; }
</style>
</head>
<body>
  <h1>PANEL ADMIN / TROLL</h1>
  <p><a href="/bourse" target="_blank">Ouvrir la bourse</a> | <a href="/">Recherche</a></p>

  <div class="box">
    <h3>Mot de passe</h3>
    <input type="password" id="pwd" value="admin123">
  </div>

  <div class="box">
    <h3>Contrôle des actions</h3>
    <div id="controls"></div>
  </div>

  <div class="box">
    <h3>Trolls globaux</h3>
    <button class="misc" onclick="send({action:'toggle_freeze'})">Geler / Dégeler le marché</button>
    <button class="down" onclick="send({action:'toggle_flip'})">Retourner l'écran (180°)</button><br><br>
    <input type="text" id="alertMsg" placeholder="Message d'alerte flash..." style="width:65%;">
    <button class="down" onclick="send({action:'alert', msg:document.getElementById('alertMsg').value})">Envoyer</button>
    <button class="misc" onclick="send({action:'alert', msg:''})">Effacer</button>
  </div>

<script>
const syms = ['PI-CORP', 'GUS-COIN', 'WIFI-SA'];
const cDiv = document.getElementById('controls');
syms.forEach(s => {
  cDiv.innerHTML += `
    <div style="margin-bottom:10px;">
      <b>${s}</b> :
      <button class="up" onclick="send({action:'mult', symbol:'${s}', factor:1.5})">BOOM +50%</button>
      <button class="down" onclick="send({action:'mult', symbol:'${s}', factor:0.4})">CRASH -60%</button>
      <input type="number" step="0.01" id="set-${s}" placeholder="Prix exact" style="width:100px;">
      <button class="misc" onclick="send({action:'set', symbol:'${s}', price:parseFloat(document.getElementById('set-${s}').value)})">OK</button>
    </div>`;
});

async function send(payload) {
  payload.password = document.getElementById('pwd').value;
  const r = await fetch('/api/admin', {
    method: 'POST',
    headers: {'Content-Type': 'application/json'},
    body: JSON.stringify(payload)
  });
  if (!r.ok) alert('Mot de passe incorrect !');
}
</script>
</body>
</html>"""


class Handler(BaseHTTPRequestHandler):
    def _send(self, code, content, ctype="text/html; charset=utf-8"):
        data = content.encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        host = self.headers.get("Host", "").split(":")[0].lower()
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path
        qs = urllib.parse.parse_qs(parsed.query)

        if path == "/" and host in ("bourse.local", "banque.local"):
            self._send(200, HTML_BOURSE)
            return

        if path == "/":
            q = qs.get("q", [""])[0].strip()
            ql = q.lower()
            if any(w in ql for w in ["bourse", "action", "cac", "crypto"]):
                self.send_response(302)
                self.send_header("Location", "/bourse")
                self.end_headers()
                return
            results = ""
            if q:
                q_esc = html.escape(q)
                results = (
                    f'<div class="res"><b>Résultats pour « {q_esc} » :</b><br><br>'
                    f'• Aucune preuve scientifique trouvée.<br>'
                    f'• Essaie plutôt de chercher <a href="/bourse">bourse</a>.</div>'
                )
            page = HTML_INDEX.replace("__QUERY__", html.escape(q)).replace("__RESULTS__", results)
            self._send(200, page)

        elif path == "/bourse":
            self._send(200, HTML_BOURSE)

        elif path == "/admin":
            self._send(200, HTML_ADMIN)

        elif path == "/api/state":
            with lock:
                payload = json.dumps(state)
            self._send(200, payload, "application/json")

        else:
            self._send(404, "<h1>404 - Perdu sur le mini-internet</h1>")

    def do_POST(self):
        if self.path != "/api/admin":
            self._send(404, "Not found")
            return
        length = int(self.headers.get("Content-Length", 0))
        body = json.loads(self.rfile.read(length).decode("utf-8"))
        if body.get("password") != ADMIN_PASSWORD:
            self._send(403, '{"error":"forbidden"}', "application/json")
            return

        action = body.get("action")
        with lock:
            if action == "mult" and body.get("symbol") in state["stocks"]:
                s = state["stocks"][body["symbol"]]
                s["price"] = max(0.01, round(s["price"] * float(body.get("factor", 1)), 2))
                s["history"].append(s["price"])
            elif action == "set" and body.get("symbol") in state["stocks"]:
                val = body.get("price")
                if val is not None and val == val:
                    s = state["stocks"][body["symbol"]]
                    s["price"] = max(0.01, round(float(val), 2))
                    s["history"].append(s["price"])
            elif action == "toggle_freeze":
                state["frozen"] = not state["frozen"]
            elif action == "toggle_flip":
                state["troll_flip"] = not state["troll_flip"]
            elif action == "alert":
                state["alert"] = str(body.get("msg", ""))[:120]

        self._send(200, '{"ok":true}', "application/json")

    def log_message(self, format, *args):
        pass


if __name__ == "__main__":
    threading.Thread(target=market_loop, daemon=True).start()
    print(f"Mini-Internet lancé sur http://0.0.0.0:{PORT}")
    print(f"Admin : http://<ip-du-pi>:{PORT}/admin")
    ThreadingHTTPServer(("0.0.0.0", PORT), Handler).serve_forever()
