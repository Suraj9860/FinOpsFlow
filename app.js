/* FinOpsFlow platform shell
   Each teammate's module registers itself via FinOps.register({...}).
   The shell builds the sidebar, the shared KPI strip and the cross-module
   Unit Economics join. Modules never touch each other's code. */
window.FinOps = (function () {
  "use strict";
  const NS = "http://www.w3.org/2000/svg";

  /* ---- currency engine (USD ⇄ INR) -------------------------------------- */
  const CUR = { code: "USD", rate: 1 };
  const inrRate = () => (window.FINOPS_DATA && window.FINOPS_DATA.meta.inrRate) || 83.5;
  function setCurrency(code) {
    CUR.code = code === "INR" ? "INR" : "USD";
    CUR.rate = CUR.code === "INR" ? inrRate() : 1;
    document.querySelectorAll(".cur-btn").forEach(b => b.classList.toggle("active", b.dataset.cur === CUR.code));
    syncChrome();
    const current = document.querySelector(".nav-item.active")?.dataset.view || "home";
    go(current);
  }
  // money(n): convert + format in the active currency; moneyUSD(n): raw USD
  const money = (n, d = 0) => {
    const v = n * CUR.rate;
    const s = v.toLocaleString(CUR.code === "INR" ? "en-IN" : "en-US", { maximumFractionDigits: d, minimumFractionDigits: d });
    return (CUR.code === "INR" ? "₹" : "$") + s;
  };
  const moneyUSD = (n, d = 0) => "$" + n.toLocaleString("en-US", { maximumFractionDigits: d, minimumFractionDigits: d });
  const usd = (n) => money(n);
  function svgEl(tag, attrs = {}) {
    const e = document.createElementNS(NS, tag);
    for (const k in attrs) e.setAttribute(k, attrs[k]);
    return e;
  }
  // currency-aware compact formatter for chart axes
  const fmtAxis = (v) => {
    const c = v * CUR.rate, sym = CUR.code === "INR" ? "₹" : "$";
    return c >= 1e6 ? sym + (c / 1e6).toFixed(1) + "M" : c >= 1e3 ? sym + Math.round(c / 1e3) + "k" : sym + Math.round(c);
  };
  const legend = (names, colors) =>
    names.map((n, i) => `<span><i class="dot" style="background:${colors[i] || "#ff5c3d"}"></i>${n}</span>`).join("");

  /* stacked columns: rows=[{label, values:{series:val}}] */
  function stackedBars(el, rows, names, colors) {
    const W = 720, H = 260, P = { l: 48, r: 8, t: 12, b: 26 };
    const svg = svgEl("svg", { viewBox: `0 0 ${W} ${H}` });
    const totals = rows.map(r => names.reduce((s, n) => s + (r.values[n] || 0), 0));
    const maxT = Math.max(...totals);
    const cw = (W - P.l - P.r) / rows.length;
    for (let i = 0; i <= 4; i++) {
      const v = (maxT / 4) * i;
      const y = H - P.b - (v / maxT) * (H - P.t - P.b);
      svg.appendChild(svgEl("line", { x1: P.l, x2: W - P.r, y1: y, y2: y, stroke: "#16181d14" }));
      const t = svgEl("text", { x: P.l - 8, y: y + 4, "text-anchor": "end", "font-size": 11, fill: "#5a616d" });
      t.textContent = fmtAxis(v); svg.appendChild(t);
    }
    rows.forEach((r, i) => {
      let y0 = H - P.b;
      const bw = cw * 0.56, x = P.l + cw * i + (cw - bw) / 2;
      names.forEach((n, j) => {
        const h = ((r.values[n] || 0) / maxT) * (H - P.t - P.b);
        y0 -= h;
        svg.appendChild(svgEl("rect", { x, y: y0, width: bw, height: Math.max(h, 0), fill: colors[j] || "#ff5c3d", rx: 2,
          style: `animation-delay:${i * 110 + j * 70}ms` }));
      });
      const label = svgEl("text", { x: P.l + cw * i + cw / 2, y: H - P.b + 16, "text-anchor": "middle", "font-size": 10.5, fill: "#5a616d" });
      label.textContent = r.label; svg.appendChild(label);
    });
    el.appendChild(svg);
    const lg = document.createElement("div"); lg.className = "legend"; lg.innerHTML = legend(names, colors); el.appendChild(lg);
  }

  /* grouped columns: series=[{name,color,values:[..]}], labels=[..] */
  function groupedBars(el, labels, series) {
    const W = 720, H = 240, P = { l: 48, r: 8, t: 12, b: 26 };
    const svg = svgEl("svg", { viewBox: `0 0 ${W} ${H}` });
    const maxV = Math.max(...series.flatMap(s => s.values));
    const cw = (W - P.l - P.r) / labels.length;
    for (let i = 0; i <= 4; i++) {
      const v = (maxV / 4) * i;
      const y = H - P.b - (v / maxV) * (H - P.t - P.b);
      svg.appendChild(svgEl("line", { x1: P.l, x2: W - P.r, y1: y, y2: y, stroke: "#16181d14" }));
      const t = svgEl("text", { x: P.l - 8, y: y + 4, "text-anchor": "end", "font-size": 11, fill: "#5a616d" });
      t.textContent = fmtAxis(v); svg.appendChild(t);
    }
    labels.forEach((lb, i) => {
      const gw = cw * 0.72, x0 = P.l + cw * i + (cw - gw) / 2, bw = gw / series.length;
      series.forEach((s, j) => {
        const h = (s.values[i] / maxV) * (H - P.t - P.b);
        svg.appendChild(svgEl("rect", { x: x0 + bw * j, y: H - P.b - h, width: bw - 2, height: Math.max(h, 0), fill: s.color, rx: 2,
          style: `animation-delay:${i * 90 + j * 80}ms` }));
      });
      const label = svgEl("text", { x: P.l + cw * i + cw / 2, y: H - P.b + 16, "text-anchor": "middle", "font-size": 10.5, fill: "#5a616d" });
      label.textContent = lb; svg.appendChild(label);
    });
    el.appendChild(svg);
    const lg = document.createElement("div"); lg.className = "legend";
    lg.innerHTML = legend(series.map(s => s.name), series.map(s => s.color)); el.appendChild(lg);
  }

  function doughnut(el, slices, labelFn, sub) {
    const S = 220, cx = S / 2, cy = S / 2, R = 82, r = 52;
    const svg = svgEl("svg", { viewBox: `0 0 ${S} ${S}`, style: "max-width:220px;margin:0 auto" });
    const total = slices.reduce((s, x) => s + x.value, 0);
    let a0 = -Math.PI / 2;
    slices.forEach((sl, i) => {
      const a1 = a0 + (sl.value / total) * Math.PI * 2, large = a1 - a0 > Math.PI ? 1 : 0;
      const A = (a, rad) => [cx + rad * Math.cos(a), cy + rad * Math.sin(a)];
      const [x1, y1] = A(a0, R), [x2, y2] = A(a1, R), [x3, y3] = A(a1, r), [x4, y4] = A(a0, r);
      svg.appendChild(svgEl("path", {
        d: `M${x1} ${y1} A${R} ${R} 0 ${large} 1 ${x2} ${y2} L${x3} ${y3} A${r} ${r} 0 ${large} 0 ${x4} ${y4} Z`, fill: sl.color,
        style: `animation-delay:${i * 160}ms`,
      }));
      a0 = a1;
    });
    const t1 = svgEl("text", { x: cx, y: cy - 4, "text-anchor": "middle", "font-size": 19, "font-weight": 700, fill: "#16181d" });
    t1.textContent = labelFn ? labelFn(total) : "";
    const t2 = svgEl("text", { x: cx, y: cy + 14, "text-anchor": "middle", "font-size": 10, fill: "#5a616d" });
    t2.textContent = sub || "total";
    svg.appendChild(t1); svg.appendChild(t2); el.appendChild(svg);
    const lg = document.createElement("div"); lg.className = "legend";
    lg.innerHTML = slices.map(sl => `<span><i class="dot" style="background:${sl.color}"></i>${sl.name} · ${(100 * sl.value / total).toFixed(1)}%</span>`).join("");
    el.appendChild(lg);
  }

  /* ---- tween: animate one value from a→b, calling fn each frame -------- */
  function tween(from, to, fn, dur = 700) {
    const t0 = performance.now();
    function step(t) {
      const p = Math.min(1, (t - t0) / dur);
      const eased = 1 - Math.pow(1 - p, 3);
      fn(from + (to - from) * eased);
      if (p < 1) requestAnimationFrame(step);
    }
    requestAnimationFrame(step);
  }

  /* animatedBars: builds a bar chart ONCE and exposes .set(values, labels)
     which smoothly tweens each bar to its new value (the "moving" effect). */
  function animatedBars(el, items, opts = {}) {
    const colors = opts.colors || ["#FF5C3D", "#7B61C4", "#1D7A45", "#43CFEE", "#40C8E0"];
    const W = 700, H = 220, P = { l: 56, r: 16, t: 14, b: 30 };
    const svg = svgEl("svg", { viewBox: `0 0 ${W} ${H}`, style: "width:100%;height:auto;display:block" });
    el.appendChild(svg);
    const base = H - P.b, plotH = H - P.t - P.b;
    const cw = (W - P.l - P.r) / items.length;
    const maxRef = Math.max(...items.map(it => it.value), 1);

    // gridlines
    for (let g = 0; g <= 4; g++) {
      const y = base - (g / 4) * plotH;
      svg.appendChild(svgEl("line", { x1: P.l, x2: W - P.r, y1: y, y2: y, stroke: "#16181d14" }));
      const lab = svgEl("text", { x: P.l - 8, y: y + 4, "text-anchor": "end", "font-size": 10, fill: "#5a616d", class: "axl" });
      lab.textContent = fmtAxis((maxRef / 4) * g); svg.appendChild(lab);
    }
    // bars
    const bars = [], xlabs = [];
    items.forEach((it, i) => {
      const x = P.l + cw * i + cw * 0.25;
      const r = svgEl("rect", { x, y: base, width: cw * 0.5, height: 0, rx: 3, fill: colors[i % colors.length] });
      svg.appendChild(r);
      bars.push(r);
      const xl = svgEl("text", { x: P.l + cw * i + cw * 0.5, y: H - P.b + 16, "text-anchor": "middle", "font-size": 10, fill: "#5a616d" });
      xl.textContent = it.label; svg.appendChild(xl); xlabs.push(xl);
      // enter-glow animation
      r.style.animation = "fm-seg .6s var(--ease) both";
      r.style.animationDelay = (i * 90) + "ms";
    });

    function layout(vals, ref) {
      vals.forEach((v, i) => {
        const h = Math.max(2, (v / ref) * plotH);
        bars[i].setAttribute("height", h);
        bars[i].setAttribute("y", base - h);
      });
      for (let g = 0; g <= 4; g++) {
        const ax = svg.querySelectorAll(".axl")[g];
        if (ax) ax.textContent = fmtAxis((ref / 4) * g);
      }
    }
    // initial: grow from 0 to values
    const startVals = items.map(() => 0);
    layout(startVals, maxRef);
    tween(0, 1, p => {
      layout(items.map((it, i) => it.value * p), maxRef);
    }, 900);

    // public: smoothly move to new values (also updates labels)
    svg.set = function (newItems) {
      const from = svg.cur || newItems.map(() => 0);
      const to = newItems.map(it => it.value);
      const ref = Math.max(...to, 1);
      const fromVals = newItems.map((it, i) => (from[i] != null ? from[i] : 0));
      newItems.forEach((it, i) => { if (xlabs[i]) xlabs[i].textContent = it.label; });
      tween(0, 1, p => {
        layout(newItems.map((_, i) => fromVals[i] + (to[i] - fromVals[i]) * p), ref);
      });
      svg.cur = to;
    };
    svg.cur = items.map(it => it.value);
    return svg;
  }

  const modules = {};
  function register(m) { modules[m.id] = m; }

  /* ---- motion helpers ---------------------------------------------------- */
  function animateIn(el) {
    if (!el) return;
    el.style.setProperty("--i", "0");
    requestAnimationFrame(() => { el.style.animation = "none"; void el.offsetWidth; el.style.animation = ""; });
  }
  function countUp(el, to, decimals = 0, prefix = "", suffix = "") {
    if (!el) return;
    const dur = 1100, t0 = performance.now();
    const locale = CUR.code === "INR" ? "en-IN" : "en-US";
    function tick(t) {
      const p = Math.min(1, (t - t0) / dur);
      const eased = 1 - Math.pow(1 - p, 3);
      const val = Math.round(to * eased * 1000) / 1000;
      el.textContent = prefix + val.toLocaleString(locale, { maximumFractionDigits: decimals, minimumFractionDigits: decimals }) + suffix;
      if (p < 1) requestAnimationFrame(tick);
    }
    requestAnimationFrame(tick);
  }
  function staggerList(el, ms = 55) {
    if (!el) return;
    [...el.children].forEach((c, i) => { c.style.setProperty("--i", i); });
    void el.offsetWidth;
  }

  /* ---- shared views ------------------------------------------------------ */
  const sharedViews = {
    home: {
      group: "Platform",
      title: "FinOpsFlow · Home",
      sub: () => "Cross-module snapshot — cost, deals and accounts in one place",
      render(v) {
        const parts = Object.values(modules).filter(m => m.kpis && m.kpis());
        const tiles = parts.flatMap(m => m.kpis().map(k => ({ ...k, mod: m.label })));
        const fin = modules.finops && window.FINOPS_DATA;
        const deals = modules.deals && window.DEALS_DATA;
        let snapshot = "";
        if (fin && deals) {
          snapshot = `
            <div class="card">
              <h2>Monthly cost vs. deal revenue</h2>
              <p class="sub">FinOps billed spend vs. CRM closed value, month on month — where the gap widens is where margin leaks</p>
              <div id="snap"></div>
            </div>
            <div class="card">
              <h2>Join status</h2>
              <div class="note">
                ${Object.keys(modules).map(id =>
                  `<span class="mchip ${modules[id].connected !== false ? "on" : ""}">${modules[id].label}</span>`).join(" ")}
                <br><br>
                Cost side <b>${modules.finops && fin ? "connected" : "stub"}</b> ·
                CRM side <b>${deals && !deals.sample ? "connected" : "sample fixture"}</b> ·
                Analytics side <b>${modules.analytics && window.ANALYTICS_DATA && !window.ANALYTICS_DATA.sample ? "connected" : "sample fixture"}</b>.
                See <code>docs/integration-guide.md</code> for how each team plugs in.
              </div>
            </div>`;
        } else {
          snapshot = `<div class="card stub">FinOps data not connected yet — run <code>python -I analyze.py</code> or see the integration guide.</div>`;
        }
        v.innerHTML = `
          <div class="kpi-strip">${tiles.map(t => `
            <div class="card kpi-mini">
              <div class="label">${t.label}</div>
              <div class="val">${t.value}</div>
              ${t.sub ? `<div class="delta ${t.cls || ""}">${t.sub}</div>` : ""}
              <div class="src">${t.mod}</div>
            </div>`).join("")}
          </div>
          ${snapshot}`;
        if (fin && deals) {
          const labels = fin.monthly.map(m => m.month.slice(5));
          groupedBars($("snap"), labels, [
            { name: "Cost (billed)", color: "#ff5c3d", values: fin.monthly.map(m => m.billed) },
            { name: "Deal revenue (closed)", color: "#1d7a45", values: deals.monthly.value },
          ]);
        }
      }
    },

    report: {
      group: "Platform",
      title: "Executive Report",
      sub: () => "Client-facing one-pager — print or save as PDF",
      render(v) {
        const fin = window.FINOPS_DATA;
        const deals = window.DEALS_DATA;
        if (!fin) { v.innerHTML = `<div class="card stub">FinOps data not connected — run <code>python -I analyze.py</code></div>`; return; }
        const t = fin.totals, o = fin.optimization;
        const best = o.levers[0];
        const units = fin.byBusinessUnit.slice(0, 5);
        const maxUnit = units.length ? units[0].cost : 1;
        const anoms = fin.anomalies;
        v.innerHTML = `
      <button class="btn print-btn" id="printBtn" style="align-self:flex-start;margin-bottom:4px">Print / Save as PDF</button>
      <div class="report" id="reportBody">
        <div class="rep-head">
          <div>
            <div class="rep-brand">FinOpsFlow</div>
            <h1>Cloud Cost &amp; Optimization — Executive Summary</h1>
            <div class="rep-meta">${fin.meta.period} · ${fin.meta.rows.toLocaleString()} charge lines · ${fin.meta.currency}${fin.meta.inrRate ? " · INR @ ₹" + fin.meta.inrRate + "/$" : ""}</div>
          </div>
          <div class="rep-stamp">CONFIDENTIAL</div>
        </div>

        <div class="rep-kpis">
          <div><div class="label">Billed</div><div class="val">${FinOps.money(t.billed)}</div></div>
          <div><div class="label">Realized discount</div><div class="val">${FinOps.money(t.realizedDiscount)}</div><div class="delta">${t.discountPct}% of bill</div></div>
          <div class="hi-box"><div class="label">Optimization potential</div><div class="val">${FinOps.money(o.totalPotential)}</div><div class="delta good">${o.pctOfBilled}% of spend recoverable</div></div>
          <div><div class="label">Monthly growth</div><div class="val">▲ ${t.momGrowth}%</div><div class="delta">Jan → Dec</div></div>
        </div>

        <h3>What the data shows</h3>
        <ul class="rep-list">
          <li><b>${best.class} is the biggest lever.</b> ${FinOps.money(best.baseSpend)} base spend; at ${(best.rate*100)}% assumed savings that recovers ${FinOps.money(best.estimatedSavings)} per year.</li>
          <li><b>Multi-cloud, near-equal mix.</b> ${fin.byProvider.map(p => `${p.name} ${p.share}%`).join(" · ")} — committed-use programs must run per provider.</li>
          <li><b>Growth is structural, not a spike.</b> ${anoms.length ? anoms.map(a => a.month).join(", ") + " flag above 1σ." : "No single-month anomaly above 1σ — a steady " + t.momGrowth + "% climb year-over-year."}</li>
        </ul>

        <h3>Optimization plan (priority order)</h3>
        <table class="rep-table">
          <thead><tr><th>Lever</th><th class="num">Base spend</th><th class="num">Rate</th><th class="num">Annual savings</th></tr></thead>
          <tbody>
            ${o.levers.map(l => `<tr><td>${l.lever} <span class="tag ${l.class}">${l.class}</span></td>
              <td class="num">${FinOps.money(l.baseSpend)}</td>
              <td class="num">${(l.rate*100)}%</td>
              <td class="num good">−${FinOps.money(l.estimatedSavings)}</td></tr>`).join("")}
          </tbody>
        </table>

        <h3>Cost by business unit</h3>
        <div class="rep-bars">
          ${units.map(u => `
            <div class="bar-row">
              <div class="head"><span>${u.name}</span><span class="pct">${FinOps.money(u.cost)} · ${u.share}%</span></div>
              <div class="track"><div class="fill d" style="width:${(u.cost / maxUnit) * 100}%"></div></div>
            </div>`).join("")}
        </div>

        <div class="rep-reco">
          <b>Recommended next 90 days:</b>
          1) Launch ${best.class} reserved-capacity program (${FinOps.money(best.estimatedSavings)}/yr).
          2) Extend reserved coverage to the database tier, which currently captures 0% discount.
          3) Revisit the ${anoms.length ? "flagged months (" + anoms.map(a => a.month).join(", ") + ")" : "H2 capacity decisions"} that drove the year's growth.
        </div>

        <div class="rep-foot">Rates are planning assumptions (compute 30%, database 18%, storage 20%, data 15%, network 12%). Generated from ${fin.meta.source || "billing export"} — validate against provider reserved pricing before committing.</div>
      </div>`;
        document.getElementById("printBtn").addEventListener("click", () => window.print());
      }
    },

    economics: {
      group: "Platform",
      title: "Unit Economics",
      sub: () => "The join: CRM deal revenue × FinOps cost, per business unit",
      render(v) {
        const fin = window.FINOPS_DATA, deals = window.DEALS_DATA;
        if (!fin || !deals) { v.innerHTML = `<div class="card stub">Waiting for both modules to connect. FinOps: ${fin ? "ready" : "missing"} · Deals: ${deals ? "ready" : "missing"}</div>`; return; }
        const optPct = fin.optimization.pctOfBilled / 100;
        const costPerMonth = Object.fromEntries(fin.byBusinessUnit.map(b => [b.name, b.cost / 12]));
        const rows = deals.byUnit.map(u => {
          const costM = costPerMonth[u.name] || 0;
          const revM = u.deals * u.avgDealValue;
          const margin = u.deals ? revM / u.deals - costM / u.deals : 0;
          const marginPct = u.deals && revM ? (revM - costM) / revM * 100 : 0;
          const savePerDeal = u.deals ? (costM * optPct) / u.deals : 0;
          return { ...u, costM, revM, margin, marginPct, savePerDeal };
        }).sort((a, b) => b.marginPct - a.marginPct);
        const totRev = rows.reduce((s, r) => s + r.revM * 12, 0);
        const totCost = rows.reduce((s, r) => s + r.costM * 12, 0);
        const annualDeals = deals.totals.dealsClosed || 1;
        const savePerDealAvg = fin.optimization.totalPotential / annualDeals;
        const best = rows[0], worst = rows[rows.length - 1];
        v.innerHTML = `
        <div class="kpi-strip">
          <div class="card kpi-mini"><div class="label">GROSS MARGIN (blended)</div>
            <div class="val">${Math.round((totRev - totCost) / totRev * 100)}%</div>
            <div class="delta">${usd(totRev - totCost)} of ${usd(totRev)} FY deal value</div></div>
          <div class="card kpi-mini"><div class="label">BEST UNIT</div>
            <div class="val">${best.name}</div>
            <div class="delta good">${best.marginPct.toFixed(0)}% margin · ${usd(best.margin)}/deal</div></div>
          <div class="card kpi-mini"><div class="label">THINNEST UNIT</div>
            <div class="val">${worst.name}</div>
            <div class="delta ${worst.marginPct < 20 ? "warn" : ""}">${worst.marginPct.toFixed(0)}% margin · ${usd(worst.margin)}/deal</div></div>
          <div class="card kpi-mini"><div class="label">SAVINGS → DEAL ECONOMICS</div>
            <div class="val">${usd(savePerDealAvg)}/deal</div>
            <div class="delta good">${usd(fin.optimization.totalPotential)} total ÷ ${annualDeals.toLocaleString()} deals/yr</div></div>
        </div>
        <div class="card">
          <h2>Cost, revenue and margin per business unit</h2>
          <p class="sub">Costs from FinOpsFlow_Billing.csv · deal data ${deals.sample ? "from the CRM <b>sample fixture</b> (replace it)" : "from the CRM module"}</p>
          <table>
            <thead><tr>
              <th>Unit</th><th class="num">Cost / mo</th><th class="num">Deals / mo</th>
              <th class="num">Avg deal</th><th class="num">Revenue / mo</th>
              <th class="num">Cost / deal</th><th class="num">Margin / deal</th><th class="num">Savings / deal*</th>
            </tr></thead>
            <tbody>
              ${rows.map(r => `
                <tr>
                  <td><b>${r.name}</b></td>
                  <td class="num">${usd(r.costM)}</td>
                  <td class="num">${r.deals}</td>
                  <td class="num">${usd(r.avgDealValue)}</td>
                  <td class="num">${usd(r.revM)}</td>
                  <td class="num">${usd(r.costM / r.deals)}</td>
                  <td class="num ${r.margin < 0 ? "warn" : "good"}">${usd(r.margin)} (${r.marginPct.toFixed(0)}%)</td>
                  <td class="num good">${usd(r.savePerDeal)}</td>
                </tr>`).join("")}
            </tbody>
          </table>
          <div class="note" style="margin-top:10px">
            * FinOps optimization model's ${fin.optimization.pctOfBilled}% blended savings rate applied per unit.
            ${rows.filter(r => r.margin < 0).length ? `<b class="warn">${rows.filter(r => r.margin < 0).map(r => r.name).join(", ")}</b> currently loses money on every deal at the current deal volume — either re-classify the overhead or raise deal velocity.` : "All units are margin-positive at current volumes."}
          </div>
        </div>`;
      }
    },
  };

  function $(id) { return document.getElementById(id); }

  function findView(name) {
    if (sharedViews[name]) return { view: sharedViews[name], owner: "platform" };
    for (const id in modules) if (modules[id].views[name]) return { view: modules[id].views[name], owner: id };
    return null;
  }

  function go(name) {
    const found = findView(name);
    if (!found) { $("view").innerHTML = `<div class="card stub">View “${name}” not registered by any module.</div>`; return; }
    const view = found.view;
    $("viewTitle").textContent = view.title;
    $("viewSub").textContent = view.sub ? view.sub() : "";
    document.querySelectorAll(".nav-item").forEach(b => b.classList.toggle("active", b.dataset.view === name));
    view.render($("view"));
    document.querySelectorAll("[data-go]").forEach(a => a.addEventListener("click", e => { e.preventDefault(); go(a.dataset.go); }));
    $("sidebar").classList.remove("open");
    // entrance animation: force a style flush so entry animations restart
    const viewEl = $("view");
    viewEl.style.animation = "none"; void viewEl.offsetWidth; viewEl.style.animation = "";
    // walk every animated child and re-run it with staggered delays
    staggerChildren(viewEl);
    // animate KPIs counting up on every navigation
    requestAnimationFrame(() => runCountUps(viewEl));
  }

  function buildNav() {
    const nav = document.getElementById("nav");
    nav.innerHTML = "";
    const addGroup = (label, entries) => {
      if (!entries.length) return;
      const h = document.createElement("div");
      h.className = "nav-group";
      h.textContent = label;
      nav.appendChild(h);
      entries.forEach(([name, label]) => {
        const b = document.createElement("button");
        b.className = "nav-item"; b.dataset.view = name; b.textContent = label;
        nav.appendChild(b);
      });
    };
    addGroup("Platform", [
      ["home", "Home · Snapshot"],
      ["report", "Executive Report"],
      ["economics", "Unit Economics (join)"],
    ]);
    for (const id in modules) {
      const m = modules[id];
      addGroup(m.group + (m.connected === false ? " · stub" : ""),
        Object.entries(m.views).map(([n, v]) => [n, v.title]));
    }
  }

  /* keep top-bar chips in the active currency */
  function syncChrome() {
    const o = $("curUSD"), inr = $("curINR");
    if (o) o.classList.toggle("active", CUR.code === "USD");
    if (inr) inr.classList.toggle("active", CUR.code === "INR");
    const curChip = $("curChip");
    if (curChip) curChip.textContent = CUR.code;
    if (window.FINOPS_DATA) {
      const pot = $("potentialChip");
      if (pot) pot.textContent = "Save " + usd(window.FINOPS_DATA.optimization.totalPotential);
    }
  }

  function init() {
    buildNav();
    document.querySelectorAll(".nav-item").forEach(b => b.addEventListener("click", () => go(b.dataset.view)));
    $("menuBtn").addEventListener("click", () => $("sidebar").classList.toggle("open"));
    const bUsd = $("curUSD"), bInr = $("curINR");
    if (bUsd) bUsd.addEventListener("click", () => setCurrency("USD"));
    if (bInr) bInr.addEventListener("click", () => setCurrency("INR"));
    if (window.FINOPS_DATA) {
      $("periodPill").textContent = FINOPS_DATA.meta.period;
      $("rowsPill").textContent = FINOPS_DATA.meta.rows.toLocaleString() + " lines";
    }
    syncChrome();
    go("home");
  }

  /* re-run entry animations on existing children, preserving each element's stagger delay.
     SVG elements are left alone — their CSS animations (.view svg *) handle themselves. */
  function staggerChildren(root) {
    const els = root.querySelectorAll(".bar-row, .lever, .kpi-mini, .card, .kpi, .legend");
    els.forEach((el) => {
      const delay = el.style.animationDelay;
      el.style.animation = "none";
      el.style.animationDelay = delay;
      void el.offsetWidth;
      el.style.animation = "";
    });
  }

  /* count-up helpers: re-trigger on any re-render (keeps the currency symbol) */
  function runCountUps(root) {
    root.querySelectorAll(".kpi-mini .val, .kpi .val").forEach(el => {
      const raw = el.textContent;
      const pre = raw.match(/^[$₹]/) ? raw[0] : "";
      const suf = raw.trimEnd().endsWith("×") ? "×" : "";
      const txt = raw.replace(/[^0-9.]/g, "");
      if (!/\d/.test(txt)) return;
      countUp(el, parseFloat(txt) || 0, 0, pre, suf);
    });
    staggerList(root);
  }

  return { usd, money, moneyUSD, setCurrency, syncChrome, fmtAxis, svgEl, stackedBars, groupedBars, doughnut,
    animatedBars, tween, register, modules, init, sharedViews, go,
    animateIn, countUp, staggerList };
})();
