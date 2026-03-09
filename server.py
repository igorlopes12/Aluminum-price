#!/usr/bin/env python
"""
Ball Intel Dashboard Server
----------------------------
Run:  uv run python server.py
Open: http://localhost:5000

Routes:
  GET  /        → dashboard HTML with control panel injected
  POST /run     → start the CrewAI run in background
  GET  /stream  → SSE stream of crew logs
  GET  /status  → {"running": bool}
"""

import json
import os
import queue
import subprocess
import threading
from pathlib import Path

from flask import Flask, Response, jsonify

app = Flask(__name__)

BASE_DIR = Path(__file__).parent
DASHBOARD_HTML = BASE_DIR / "aluminum_dashboard.html"

# ── Global run state ──────────────────────────────────────────────────────────
_state: dict = {"running": False, "log_queue": queue.Queue()}
_state_lock = threading.Lock()


# ── Control panel widget (injected before </body>) ─────────────────────────────
_CONTROL_PANEL = """
<link href="https://fonts.googleapis.com/css2?family=DM+Mono:wght@400;500&display=swap" rel="stylesheet">
<style>
  #crew-panel {
    position: fixed; bottom: 24px; right: 24px; z-index: 9999;
    width: 400px; background: #111318; border: 1px solid #1e2330;
    border-radius: 12px; overflow: hidden;
    box-shadow: 0 8px 40px rgba(0,0,0,.7);
    font-family: 'DM Mono', monospace;
    transition: height .3s ease;
  }
  #crew-panel-header {
    display: flex; align-items: center; justify-content: space-between;
    padding: 10px 14px; border-bottom: 1px solid #1e2330;
    background: #181c23; cursor: pointer; user-select: none;
  }
  #crew-panel-title {
    display: flex; align-items: center; gap: 8px;
    font-size: .73rem; color: #c8a96e; letter-spacing: .1em; text-transform: uppercase;
  }
  #crew-panel-controls { display: flex; align-items: center; gap: 8px; }
  #crew-run-btn {
    padding: 5px 13px; border: none; border-radius: 6px;
    background: #c8a96e; color: #0a0c0f;
    font-family: 'DM Mono', monospace; font-size: .7rem; font-weight: 700;
    cursor: pointer; letter-spacing: .06em; transition: opacity .2s;
    white-space: nowrap;
  }
  #crew-run-btn:disabled { opacity: .4; cursor: not-allowed; }
  #crew-collapse-btn {
    background: none; border: none; color: #6b7280; cursor: pointer;
    font-size: .85rem; padding: 2px 4px; line-height: 1;
  }
  #crew-body { transition: max-height .3s ease; overflow: hidden; max-height: 320px; }
  #crew-log {
    height: 260px; overflow-y: auto; padding: 10px 14px;
    font-size: .68rem; line-height: 1.65; color: #6b7280;
    background: #0a0c0f;
  }
  #crew-log::-webkit-scrollbar { width: 4px; }
  #crew-log::-webkit-scrollbar-track { background: #0a0c0f; }
  #crew-log::-webkit-scrollbar-thumb { background: #1e2330; border-radius: 2px; }
  .log-line { white-space: pre-wrap; word-break: break-all; }
  .log-err  { color: #ff4d4d; }
  .log-done { color: #3ddc84; font-weight: 600; }
  .log-agent { color: #c8a96e; }
  .log-task  { color: #4a9eff; }
  #crew-status-bar {
    padding: 6px 14px; font-size: .63rem; color: #6b7280;
    border-top: 1px solid #1e2330; background: #111318;
    display: flex; align-items: center; gap: 7px;
  }
  .sdot { width: 6px; height: 6px; border-radius: 50%; background: #6b7280; flex-shrink: 0; }
  .sdot.running { background: #f5c842; animation: spulse 1.4s infinite; }
  .sdot.done    { background: #3ddc84; }
  .sdot.error   { background: #ff4d4d; }
  @keyframes spulse {
    0%,100% { opacity:1; transform:scale(1); }
    50%      { opacity:.3; transform:scale(1.6); }
  }
</style>

<div id="crew-panel">
  <div id="crew-panel-header" onclick="togglePanel()">
    <div id="crew-panel-title">
      <span style="font-size:.9rem">⚙</span> Ball Intel CrewAI
    </div>
    <div id="crew-panel-controls" onclick="event.stopPropagation()">
      <button id="crew-run-btn" onclick="runCrew()">▶&nbsp; Update Dashboard</button>
      <button id="crew-collapse-btn" title="Collapse">▼</button>
    </div>
  </div>
  <div id="crew-body">
    <div id="crew-log">
      <span style="color:#6b7280">Ready. Click "Update Dashboard" to fetch live data and rebuild the dashboard.</span>
    </div>
    <div id="crew-status-bar">
      <div class="sdot" id="sdot"></div>
      <span id="stext">Idle</span>
    </div>
  </div>
</div>

<script>
(function () {
  let es = null;
  let collapsed = false;

  // ── Toggle collapse ────────────────────────────────────────────────────────
  window.togglePanel = function () {
    collapsed = !collapsed;
    document.getElementById('crew-body').style.maxHeight = collapsed ? '0' : '320px';
    document.getElementById('crew-collapse-btn').textContent = collapsed ? '▲' : '▼';
  };

  // ── Start crew run ─────────────────────────────────────────────────────────
  window.runCrew = function () {
    const btn = document.getElementById('crew-run-btn');
    btn.disabled = true;
    clearLog();
    setStatus('running', 'Running crew…');
    if (collapsed) togglePanel();

    if (es) { es.close(); es = null; }

    fetch('/run', { method: 'POST' })
      .then(r => r.json())
      .then(data => {
        if (data.status === 'already_running') {
          appendLog('⚠️  Crew is already running.', '');
          streamLogs();
          return;
        }
        streamLogs();
      })
      .catch(err => {
        appendLog('❌ Failed to start: ' + err, 'log-err');
        btn.disabled = false;
        setStatus('error', 'Error starting crew');
      });
  };

  // ── SSE log streaming ──────────────────────────────────────────────────────
  function streamLogs() {
    es = new EventSource('/stream');

    es.onmessage = function (e) {
      if (e.data === '__DONE__') {
        es.close(); es = null;
        document.getElementById('crew-run-btn').disabled = false;
        setStatus('done', 'Done — reloading dashboard…');
        appendLog('✅ Crew finished. Reloading…', 'log-done');
        setTimeout(() => window.location.reload(), 1800);
        return;
      }
      try {
        const line = JSON.parse(e.data);
        const cls = classifyLine(line);
        appendLog(line, cls);
      } catch (_) {
        appendLog(e.data, '');
      }
    };

    es.onerror = function () {
      if (es) { es.close(); es = null; }
      document.getElementById('crew-run-btn').disabled = false;
      setStatus('error', 'Connection lost');
    };
  }

  // ── Helpers ────────────────────────────────────────────────────────────────
  function classifyLine(line) {
    if (/error|exception|traceback/i.test(line)) return 'log-err';
    if (/agent:|working agent/i.test(line))       return 'log-agent';
    if (/task:|executing task/i.test(line))        return 'log-task';
    return '';
  }

  function appendLog(text, cls) {
    const log = document.getElementById('crew-log');
    const el = document.createElement('div');
    el.className = 'log-line ' + cls;
    el.textContent = text;
    log.appendChild(el);
    log.scrollTop = log.scrollHeight;
  }

  function clearLog() {
    document.getElementById('crew-log').innerHTML = '';
  }

  function setStatus(state, text) {
    const dot = document.getElementById('sdot');
    dot.className = 'sdot ' + state;
    document.getElementById('stext').textContent = text;
  }

  // Auto-attach to a run already in progress when page loads
  fetch('/status')
    .then(r => r.json())
    .then(d => {
      if (d.running) {
        document.getElementById('crew-run-btn').disabled = true;
        setStatus('running', 'Crew running…');
        streamLogs();
      }
    });
})();
</script>
"""


# ── Routes ─────────────────────────────────────────────────────────────────────

@app.route("/")
def index():
    if DASHBOARD_HTML.exists():
        html = DASHBOARD_HTML.read_text(encoding="utf-8")
        html = html.replace("</body>", _CONTROL_PANEL + "\n</body>", 1)
        return html
    return _placeholder_page()


@app.route("/run", methods=["POST"])
def run_crew():
    with _state_lock:
        if _state["running"]:
            return jsonify({"status": "already_running"}), 409
        _state["running"] = True
        # Drain any previous log messages
        while not _state["log_queue"].empty():
            try:
                _state["log_queue"].get_nowait()
            except queue.Empty:
                break

    threading.Thread(target=_execute_crew, daemon=True).start()
    return jsonify({"status": "started"})


@app.route("/stream")
def stream():
    def event_gen():
        while True:
            try:
                line = _state["log_queue"].get(timeout=120)
            except queue.Empty:
                yield "data: __DONE__\n\n"
                break
            if line == "__DONE__":
                yield "data: __DONE__\n\n"
                break
            # Encode as JSON string to safely handle special chars
            yield f"data: {json.dumps(line)}\n\n"

    return Response(
        event_gen(),
        mimetype="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@app.route("/status")
def status():
    return jsonify({"running": _state["running"]})


# ── Background crew execution ──────────────────────────────────────────────────

def _execute_crew():
  try:
    env = os.environ.copy()
    env["PYTHONUTF8"] = "1"
    env["PYTHONIOENCODING"] = "utf-8"
    env["OTEL_SDK_DISABLED"] = "true"
    env["CREWAI_DISABLE_TELEMETRY"] = "true"
    env["CREWAI_DISABLE_TRACKING"] = "true"

    process = subprocess.Popen(
      ["uv", "run", "crewai", "run"],
      stdout=subprocess.PIPE,
      stderr=subprocess.STDOUT,
      text=True,
      encoding="utf-8",
      errors="replace",
      cwd=str(BASE_DIR),
      env=env,
    )
    for line in process.stdout:
      _state["log_queue"].put(line.rstrip("\n"))
    process.wait()
  except Exception as exc:
    _state["log_queue"].put(f"[ERROR] {exc}")
  finally:
    _state["log_queue"].put("__DONE__")
    with _state_lock:
      _state["running"] = False


# ── Placeholder page (no dashboard generated yet) ─────────────────────────────

def _placeholder_page() -> str:
    return (
        """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Ball Intel — Aluminum Dashboard</title>
<style>
  body { background:#0a0c0f; color:#e8eaf0; font-family:'DM Sans',sans-serif;
         display:flex; align-items:center; justify-content:center; height:100vh; margin:0; }
  .msg { text-align:center; }
  h2   { color:#c8a96e; font-size:1.6rem; margin-bottom:.5rem; }
  p    { color:#6b7280; font-size:.9rem; line-height:1.6; }
</style>
</head>
<body>
  <div class="msg">
    <h2>No dashboard generated yet</h2>
    <p>Click <strong style="color:#c8a96e">▶ Update Dashboard</strong> in the panel<br>
       to run the crew and generate the first report.</p>
  </div>
"""
        + _CONTROL_PANEL
        + "\n</body>\n</html>"
    )


# ── Entry point ────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    print("🚀  Ball Intel Dashboard  →  http://localhost:5000")
    app.run(host="0.0.0.0", port=5000, debug=False, threaded=True)


def main():
    """Entry point for `uv run serve`."""
    print("🚀  Ball Intel Dashboard  →  http://localhost:5000")
    app.run(host="0.0.0.0", port=5000, debug=False, threaded=True)
