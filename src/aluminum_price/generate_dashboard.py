import json
import os
from datetime import datetime, timedelta
import re

# ── Tag and dot mappings ──────────────────────────────────────────────────────
TAG_CLASSES = {
    "tariff": ("tag-tariff", "TARIFF"),
    "energy": ("tag-energy", "ENERGY"),
    "supply": ("tag-supply", "SUPPLY"),
    "demand": ("tag-demand", "DEMAND"),
    "geo":    ("tag-geo",    "GEO"),
    "esg":    ("tag-esg",    "ESG"),
}

DOT_CLASSES = {
    "high":   "dot-high",
    "medium": "dot-med",
    "low":    "dot-low",
}

PRIO_CLASSES = {
    "urgent": "prio-urgent",
    "short":  "prio-short",
    "watch":  "prio-watch",
}

RISK_ICONS = {
    "high":   "⚠️",
    "medium": "🟡",
    "low":    "✅",
}

MAX_NEWS_ITEMS = 7

# ── Helper builders ───────────────────────────────────────────────────────────


def build_news_items(news_list):
    items = []
    for n in news_list[:MAX_NEWS_ITEMS]:
        dot = DOT_CLASSES.get(n["impact"], "dot-low")
        tc, tl = TAG_CLASSES.get(n["tag"], ("tag-supply", n["tag"].upper()))
        items.append(f"""
      <div class="news-item">
        <div class="impact-dot {dot}"></div>
        <div class="news-content">
          <a class="news-headline" href="{n['url']}" target="_blank" rel="noopener">{n['headline']}</a>
          <div class="news-meta"><span>{n['source']}</span><span>{n['date']}</span></div>
        </div>
        <span class="news-tag {tc}">{tl}</span>
      </div>""")
    return "\n".join(items)


def build_recommendations(recs):
    items = []
    for i, r in enumerate(recs, 1):
        pc = PRIO_CLASSES.get(r["priority"], "prio-watch")
        items.append(f"""
      <div class="rec-item">
        <div class="rec-number">{str(i).zfill(2)}</div>
        <div class="rec-body">
          <div class="rec-title">{r['title']}</div>
          <div class="rec-desc">{r['description']}</div>
          <div class="rec-priority {pc}">{r['priority_label']}</div>
        </div>
      </div>""")
    return "\n".join(items)


def sanitize_chart_series(labels, values, generated_at):
    """Keep chart labels aligned to values and avoid clearly stale year labels."""
    if not labels or not values:
        return ["Today"], [0]

    n = min(len(labels), len(values))
    labels = labels[-n:]
    values = values[-n:]

    years = []
    for label in labels:
        match = re.search(r"(19|20)\d{2}", str(label))
        if match:
            years.append(int(match.group(0)))

    current_year = datetime.now().year
    if years and max(years) < current_year:
        try:
            base = datetime.strptime(generated_at, "%Y-%m-%d")
        except Exception:
            base = datetime.now()
        labels = [
            (base - timedelta(days=(n - i - 1))).strftime("%d %b")
            for i in range(n)
        ]

    return labels, values


# ── Main renderer ─────────────────────────────────────────────────────────────

def render_dashboard(data: dict) -> str:
    r = data["risk"]
    p = data["price"]
    dist = data["impact_distribution"]
    total = dist["high"] + dist["medium"] + dist["low"]
    high_pct = round(dist["high"] / total * 100) if total else 0
    medium_pct = round(dist["medium"] / total * 100) if total else 0
    low_pct = round(dist["low"] / total * 100) if total else 0

    delta_class = "delta-up" if p["trend"] == "up" else "delta-down"
    delta_arrow = "▲" if p["trend"] == "up" else "▼"
    delta_sign = "+" if p["trend"] == "up" else "-"
    risk_icon = RISK_ICONS.get(r["level"], "⚠️")
    top_arrow = "▲" if p["trend"] == "up" else "▼"

    labels, prices = sanitize_chart_series(
      p["history_labels"],
      p["history_values"],
      data.get("generated_at", datetime.now().strftime("%Y-%m-%d")),
    )
    chart_labels = json.dumps(labels)
    chart_prices = json.dumps(prices)

    news_html = build_news_items(data["news"])
    recs_html = build_recommendations(data["recommendations"])

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>Aluminum Market Intelligence — Ball Corporation</title>
<script src="https://cdnjs.cloudflare.com/ajax/libs/Chart.js/4.4.1/chart.umd.min.js"></script>
<link href="https://fonts.googleapis.com/css2?family=Bebas+Neue&family=DM+Sans:wght@300;400;500;600&family=DM+Mono:wght@400;500&display=swap" rel="stylesheet">
<style>
  :root {{
    --bg:#0a0c0f; --surface:#111318; --surface2:#181c23; --border:#1e2330;
    --accent:#c8a96e; --accent2:#4a9eff;
    --red:#ff4d4d; --yellow:#f5c842; --green:#3ddc84;
    --text:#e8eaf0; --muted:#6b7280;
    --font-display:'Bebas Neue',sans-serif;
    --font-body:'DM Sans',sans-serif;
    --font-mono:'DM Mono',monospace;
  }}
  *{{margin:0;padding:0;box-sizing:border-box}}
  body{{background:var(--bg);color:var(--text);font-family:var(--font-body);min-height:100vh;overflow-x:hidden}}
  body::before{{content:'';position:fixed;inset:0;background-image:url("data:image/svg+xml,%3Csvg viewBox='0 0 256 256' xmlns='http://www.w3.org/2000/svg'%3E%3Cfilter id='noise'%3E%3CfeTurbulence type='fractalNoise' baseFrequency='0.9' numOctaves='4' stitchTiles='stitch'/%3E%3C/filter%3E%3Crect width='100%25' height='100%25' filter='url(%23noise)' opacity='0.03'/%3E%3C/svg%3E");pointer-events:none;z-index:1000;opacity:.4}}
  header{{border-bottom:1px solid var(--border);padding:0 2.5rem;display:flex;align-items:center;justify-content:space-between;height:64px;position:sticky;top:0;background:rgba(10,12,15,.95);backdrop-filter:blur(12px);z-index:100}}
  .logo{{display:flex;align-items:center;gap:12px}}
  .logo-mark{{width:32px;height:32px;background:var(--accent);clip-path:polygon(50% 0%,100% 25%,100% 75%,50% 100%,0% 75%,0% 25%)}}
  .logo-text{{font-family:var(--font-display);font-size:1.4rem;letter-spacing:.08em}}
  .logo-text span{{color:var(--accent)}}
  .header-right{{display:flex;align-items:center;gap:1.5rem}}
  .date-badge{{font-family:var(--font-mono);font-size:.75rem;color:var(--muted);border:1px solid var(--border);padding:4px 10px;border-radius:4px}}
  .live-badge{{display:flex;align-items:center;gap:6px;font-size:.72rem;font-weight:600;color:var(--green);letter-spacing:.1em;text-transform:uppercase}}
  .live-dot{{width:6px;height:6px;background:var(--green);border-radius:50%;animation:pulse 2s infinite}}
  @keyframes pulse{{0%,100%{{opacity:1;transform:scale(1)}}50%{{opacity:.4;transform:scale(1.5)}}}}
  main{{padding:2rem 2.5rem;max-width:1400px;margin:0 auto;display:flex;flex-direction:column;gap:1.5rem}}
  .risk-banner{{background:linear-gradient(135deg,#1a0f0f 0%,#1a1208 50%,#0f1a0f 100%);border:1px solid #2a1f1f;border-radius:12px;padding:1.5rem 2rem;display:flex;align-items:center;justify-content:space-between;animation:slideIn .6s ease}}
  @keyframes slideIn{{from{{opacity:0;transform:translateY(-12px)}}to{{opacity:1;transform:translateY(0)}}}}
  .risk-left{{display:flex;align-items:center;gap:1.5rem}}
  .risk-icon{{font-size:2.5rem;line-height:1}}
  .risk-label{{font-family:var(--font-mono);font-size:.7rem;color:var(--muted);letter-spacing:.15em;text-transform:uppercase;margin-bottom:4px}}
  .risk-title{{font-family:var(--font-display);font-size:1.8rem;letter-spacing:.05em}}
  .risk-title.high{{color:var(--red)}} .risk-title.medium{{color:var(--yellow)}} .risk-title.low{{color:var(--green)}}
  .risk-desc{{font-size:.85rem;color:var(--muted);max-width:480px;line-height:1.5}}
  .risk-score-wrap{{text-align:right}}
  .risk-score-label{{font-family:var(--font-mono);font-size:.7rem;color:var(--muted);letter-spacing:.1em;text-transform:uppercase}}
  .risk-score{{font-family:var(--font-display);font-size:4rem;line-height:1}}
  .risk-score.high{{color:var(--red);text-shadow:0 0 40px rgba(255,77,77,.4)}}
  .risk-score.medium{{color:var(--yellow);text-shadow:0 0 40px rgba(245,200,66,.4)}}
  .risk-score.low{{color:var(--green);text-shadow:0 0 40px rgba(61,220,132,.4)}}
  .risk-score span{{font-size:1.2rem;color:var(--muted)}}
  .gauge-bar{{height:4px;background:var(--border);border-radius:2px;margin-top:8px;width:120px;overflow:hidden}}
  .gauge-fill{{height:100%;background:linear-gradient(90deg,var(--green),var(--yellow),var(--red));border-radius:2px}}
  .grid-3{{display:grid;grid-template-columns:repeat(3,1fr);gap:1rem}}
  .card{{background:var(--surface);border:1px solid var(--border);border-radius:12px;padding:1.25rem 1.5rem;animation:fadeUp .5s ease both}}
  .card:nth-child(1){{animation-delay:.1s}} .card:nth-child(2){{animation-delay:.2s}} .card:nth-child(3){{animation-delay:.3s}}
  @keyframes fadeUp{{from{{opacity:0;transform:translateY(16px)}}to{{opacity:1;transform:translateY(0)}}}}
  .card-label{{font-family:var(--font-mono);font-size:.68rem;color:var(--muted);letter-spacing:.15em;text-transform:uppercase;margin-bottom:.5rem}}
  .card-value{{font-family:var(--font-display);font-size:2.2rem;letter-spacing:.03em;line-height:1}}
  .card-value.gold{{color:var(--accent)}} .card-value.blue{{color:var(--accent2)}}
  .card-sub{{font-size:.78rem;color:var(--muted);margin-top:4px;display:flex;align-items:center;gap:6px}}
  .delta-up{{color:var(--red)}} .delta-down{{color:var(--green)}}
  .grid-main{{display:grid;grid-template-columns:1fr 380px;gap:1.5rem;align-items:stretch}}
  .chart-card{{background:var(--surface);border:1px solid var(--border);border-radius:12px;padding:1.5rem}}
  .chart-header{{display:flex;justify-content:space-between;align-items:flex-start;margin-bottom:1.25rem}}
  .chart-tabs{{display:flex;gap:4px;background:var(--bg);border:1px solid var(--border);border-radius:6px;padding:3px}}
  .tab{{padding:4px 12px;border-radius:4px;font-family:var(--font-mono);font-size:.72rem;cursor:pointer;color:var(--muted);border:none;background:transparent;transition:all .2s}}
  .tab.active{{background:var(--surface2);color:var(--accent);border:1px solid var(--border)}}
  canvas{{max-height:220px}}
  .section-title{{font-family:var(--font-display);font-size:1.1rem;letter-spacing:.1em;color:var(--text);margin-bottom:1rem;display:flex;align-items:center;gap:8px}}
  .section-title::after{{content:'';flex:1;height:1px;background:var(--border)}}
  .impact-card{{background:var(--surface);border:1px solid var(--border);border-radius:12px;padding:1.5rem}}
  .impact-row{{display:flex;align-items:center;gap:1rem;margin-bottom:.75rem}}
  .impact-row:last-child{{margin-bottom:0}}
  .impact-label{{font-size:.78rem;color:var(--muted);width:60px;flex-shrink:0}}
  .impact-track{{flex:1;height:6px;background:var(--border);border-radius:3px;overflow:hidden}}
  .impact-bar{{height:100%;border-radius:3px;transition:width 1s ease}}
  .bar-high{{background:var(--red)}} .bar-med{{background:var(--yellow)}} .bar-low{{background:var(--green)}}
  .impact-count{{font-family:var(--font-mono);font-size:.75rem;color:var(--text);width:20px;text-align:right}}
  .news-card{{background:var(--surface);border:1px solid var(--border);border-radius:12px;overflow:hidden;display:flex;flex-direction:column;max-height:640px;height:100%}}
  .news-header{{padding:1rem 1.5rem;border-bottom:1px solid var(--border);display:flex;justify-content:space-between;align-items:center}}
  .news-list{{overflow-y:auto;max-height:580px}}
  .news-list::-webkit-scrollbar{{width:6px}}
  .news-list::-webkit-scrollbar-track{{background:var(--surface)}}
  .news-list::-webkit-scrollbar-thumb{{background:var(--border);border-radius:8px}}
  .news-item{{padding:.8rem 1rem;border-bottom:1px solid var(--border);display:grid;grid-template-columns:auto 1fr auto;gap:.8rem;align-items:start;transition:background .2s;cursor:pointer}}
  .news-item:hover{{background:var(--surface2)}} .news-item:last-child{{border-bottom:none}}
  .impact-dot{{width:8px;height:8px;border-radius:50%;margin-top:6px;flex-shrink:0}}
  .dot-high{{background:var(--red);box-shadow:0 0 8px rgba(255,77,77,.5)}}
  .dot-med{{background:var(--yellow);box-shadow:0 0 8px rgba(245,200,66,.5)}}
  .dot-low{{background:var(--green);box-shadow:0 0 8px rgba(61,220,132,.5)}}
  a.news-headline{{font-size:.88rem;font-weight:500;color:var(--text);line-height:1.4;margin-bottom:4px;display:block;text-decoration:none;transition:color .2s}}
  a.news-headline:hover{{color:var(--accent);text-decoration:underline}}
  .news-meta{{font-family:var(--font-mono);font-size:.68rem;color:var(--muted);display:flex;gap:10px}}
  .news-tag{{font-family:var(--font-mono);font-size:.65rem;padding:2px 8px;border-radius:3px;white-space:nowrap;align-self:start}}
  .tag-tariff{{background:rgba(74,158,255,.1);color:var(--accent2);border:1px solid rgba(74,158,255,.2)}}
  .tag-energy{{background:rgba(245,200,66,.1);color:var(--yellow);border:1px solid rgba(245,200,66,.2)}}
  .tag-supply{{background:rgba(255,77,77,.1);color:var(--red);border:1px solid rgba(255,77,77,.2)}}
  .tag-demand{{background:rgba(61,220,132,.1);color:var(--green);border:1px solid rgba(61,220,132,.2)}}
  .tag-geo{{background:rgba(200,169,110,.1);color:var(--accent);border:1px solid rgba(200,169,110,.2)}}
  .tag-esg{{background:rgba(61,220,132,.1);color:var(--green);border:1px solid rgba(61,220,132,.2)}}
  .rec-card{{background:var(--surface);border:1px solid var(--border);border-radius:12px;overflow:hidden}}
  .rec-item{{padding:1rem 1.5rem;border-bottom:1px solid var(--border);display:flex;gap:1rem;align-items:flex-start}}
  .rec-item:last-child{{border-bottom:none}}
  .rec-number{{font-family:var(--font-display);font-size:1.8rem;color:var(--border);line-height:1;flex-shrink:0;width:28px}}
  .rec-title{{font-size:.88rem;font-weight:600;color:var(--text);margin-bottom:3px}}
  .rec-desc{{font-size:.78rem;color:var(--muted);line-height:1.5}}
  .rec-priority{{font-family:var(--font-mono);font-size:.62rem;padding:2px 7px;border-radius:3px;margin-top:6px;display:inline-block}}
  .prio-urgent{{background:rgba(255,77,77,.12);color:var(--red);border:1px solid rgba(255,77,77,.25)}}
  .prio-short{{background:rgba(245,200,66,.12);color:var(--yellow);border:1px solid rgba(245,200,66,.25)}}
  .prio-watch{{background:rgba(74,158,255,.12);color:var(--accent2);border:1px solid rgba(74,158,255,.25)}}
  footer{{border-top:1px solid var(--border);padding:1.5rem 2.5rem;display:flex;justify-content:space-between;align-items:center;margin-top:1rem}}
  .footer-left{{font-family:var(--font-mono);font-size:.7rem;color:var(--muted)}}
  .footer-right{{font-family:var(--font-mono);font-size:.7rem;color:var(--muted);display:flex;gap:1.5rem}}
  .footer-tag{{color:var(--accent)}}
</style>
</head>
<body>

<header>
  <div class="logo">
    <div class="logo-mark"></div>
    <div class="logo-text">BALL <span>INTEL</span></div>
  </div>
  <div class="header-right">
    <div class="date-badge">{data["generated_at"]}</div>
    <div class="live-badge"><div class="live-dot"></div> LIVE</div>
  </div>
</header>

<main>

  <div class="risk-banner">
    <div class="risk-left">
      <div class="risk-icon">{risk_icon}</div>
      <div>
        <div class="risk-label">Weekly Market Assessment</div>
        <div class="risk-title {r['level']}">{r['label']}</div>
        <div class="risk-desc">{r['summary']}</div>
      </div>
    </div>
    <div class="risk-score-wrap">
      <div class="risk-score-label">RISK SCORE</div>
      <div class="risk-score {r['level']}">{r['score']}<span>/100</span></div>
      <div class="gauge-bar"><div class="gauge-fill" style="width:{r['score']}%"></div></div>
    </div>
  </div>

  <div class="grid-3">
    <div class="card">
      <div class="card-label">Aluminum Spot Price</div>
      <div class="card-value gold">${p['current']:,}<span style="font-size:1rem;color:var(--muted)">/t</span></div>
      <div class="card-sub"><span class="{delta_class}">{delta_arrow} {delta_sign}{abs(p['delta_pct'])}%</span> vs 30-day avg</div>
    </div>
    <div class="card">
      <div class="card-label">News Items Analyzed</div>
      <div class="card-value blue">{total}</div>
      <div class="card-sub">Last 7 days · <span style="color:var(--red)">{dist['high']} high impact</span></div>
    </div>
    <div class="card">
      <div class="card-label">Primary Risk Driver</div>
      <div class="card-value" style="font-size:1.4rem;color:var(--text)">{data['top_risk_driver']['name']}</div>
      <div class="card-sub" style="color:var(--red)">{top_arrow} {data['top_risk_driver']['horizon']}</div>
    </div>
  </div>

  <div class="grid-main">
    <div style="display:flex;flex-direction:column;gap:1.5rem">

      <div class="chart-card">
        <div class="chart-header">
          <div>
            <div class="section-title" style="margin-bottom:4px">ALUMINUM PRICE TREND</div>
            <div style="font-size:.78rem;color:var(--muted)">USD per metric ton · CME Futures</div>
          </div>
          <div class="chart-tabs">
            <button class="tab active">5D</button>
            <button class="tab">1M</button>
            <button class="tab">3M</button>
          </div>
        </div>
        <canvas id="priceChart"></canvas>
      </div>

      <div class="impact-card">
        <div class="section-title">IMPACT DISTRIBUTION</div>
        <div class="impact-row">
          <div class="impact-label">🔴 High</div>
          <div class="impact-track"><div class="impact-bar bar-high" style="width:{high_pct}%"></div></div>
          <div class="impact-count">{dist['high']}</div>
        </div>
        <div class="impact-row">
          <div class="impact-label">🟡 Medium</div>
          <div class="impact-track"><div class="impact-bar bar-med" style="width:{medium_pct}%"></div></div>
          <div class="impact-count">{dist['medium']}</div>
        </div>
        <div class="impact-row">
          <div class="impact-label">🟢 Low</div>
          <div class="impact-track"><div class="impact-bar bar-low" style="width:{low_pct}%"></div></div>
          <div class="impact-count">{dist['low']}</div>
        </div>
      </div>

    </div>

    <div class="news-card">
      <div class="news-header">
        <div class="section-title" style="margin-bottom:0">NEWS FEED</div>
      </div>
      <div class="news-list">{news_html}</div>
    </div>
  </div>

  <div>
    <div class="section-title">PROCUREMENT RECOMMENDATIONS</div>
    <div class="rec-card">
      {recs_html}
    </div>
  </div>

</main>

<footer>
  <div class="footer-left">Generated by <span class="footer-tag">Ball Intel CrewAI</span> · Powered by Gemini 2.0 Flash + SerperDev</div>
  <div class="footer-right">
    <span>Sources: Reuters · Bloomberg · FT · Mining.com · LME</span>
    <span class="footer-tag">CONFIDENTIAL — INTERNAL USE ONLY</span>
  </div>
</footer>

<script>
  const chartLabels = {chart_labels};
  const chartPrices = {chart_prices};
  const ctx = document.getElementById('priceChart').getContext('2d');
  const gradient = ctx.createLinearGradient(0, 0, 0, 220);
  gradient.addColorStop(0, 'rgba(200,169,110,0.2)');
  gradient.addColorStop(1, 'rgba(200,169,110,0)');
  new Chart(ctx, {{
    type: 'line',
    data: {{
      labels: chartLabels,
      datasets: [{{
        data: chartPrices,
        borderColor: '#c8a96e',
        borderWidth: 2,
        backgroundColor: gradient,
        fill: true,
        tension: 0.4,
        pointBackgroundColor: '#c8a96e',
        pointRadius: 4,
        pointHoverRadius: 6
      }}]
    }},
    options: {{
      responsive: true,
      plugins: {{
        legend: {{ display: false }},
        tooltip: {{
          backgroundColor: '#181c23',
          borderColor: '#1e2330',
          borderWidth: 1,
          titleColor: '#6b7280',
          bodyColor: '#e8eaf0',
          callbacks: {{ label: ctx => ' $' + ctx.parsed.y.toLocaleString() + '/t' }}
        }}
      }},
      scales: {{
        x: {{ grid: {{ color: '#1e2330' }}, ticks: {{ color: '#6b7280', font: {{ family: 'DM Mono', size: 11 }} }} }},
        y: {{ grid: {{ color: '#1e2330' }}, ticks: {{ color: '#6b7280', font: {{ family: 'DM Mono', size: 11 }}, callback: v => '$' + v.toLocaleString() }} }}
      }}
    }}
  }});
  document.querySelectorAll('.tab').forEach(tab => {{
    tab.addEventListener('click', () => {{
      document.querySelectorAll('.tab').forEach(t => t.classList.remove('active'));
      tab.classList.add('active');
    }});
  }});
</script>
</body>
</html>"""


# ── Entry point ───────────────────────────────────────────────────────────────

def generate_dashboard(json_path: str, output_path: str):
    with open(json_path, "r", encoding="utf-8") as f:
        data = json.load(f)
    html = render_dashboard(data)
    with open(output_path, "w", encoding="utf-8") as f:
        f.write(html)
    print(f"Dashboard generated: {output_path}")


if __name__ == "__main__":
    base_dir = os.path.dirname(os.path.abspath(__file__))
    json_path   = os.path.join(base_dir, "dashboard_data.json")
    output_path = os.path.join(base_dir, "aluminum_dashboard.html")
    generate_dashboard(json_path, output_path)
