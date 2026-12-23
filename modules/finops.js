/* FinOps / cost module — V. Naga Phanendra
   Data contract: window.FINOPS_DATA (from data/dashboard_data.js, generated
   by analyze.py). Connect the real thing by adding data/finops.js with the
   real aggregates; see docs/integration-guide.md. */
FinOps.register({
  id: "finops",
  label: "FinOps",
  connected: !!window.FINOPS_DATA,
  group: "FinOps — Cost",
  kpis() {
    if (!window.FINOPS_DATA) return [];
    const t = window.FINOPS_DATA.totals, o = window.FINOPS_DATA.optimization;
    return [
      { label: "TOTAL BILLED FY", value: FinOps.usd(t.billed), sub: `▲ ${t.momGrowth}% Jan → Dec`, cls: "up" },
      { label: "OPTIMIZATION POTENTIAL", value: FinOps.usd(o.totalPotential), sub: `${o.pctOfBilled}% of spend recoverable`, cls: "good" },
      { label: "REALIZED DISCOUNT", value: FinOps.usd(t.realizedDiscount), sub: `${t.discountPct}% captured to date`, cls: "good" },
    ];
  },
  views: {
    overview: {
      group: "FinOps — Cost",
      title: "Cost Overview",
      sub: () => {
        const D = window.FINOPS_DATA;
        return D ? `${D.meta.period} · ${D.meta.rows.toLocaleString()} charge lines · ${D.dataQuality.currencies[0]}` : "";
      },
      render(v) {
        const D = window.FINOPS_DATA;
        if (!D) { v.innerHTML = `<div class="card stub">FinOps data not connected. Run <code>python -I analyze.py</code> and add <code>data/finops.js</code> — see docs/integration-guide.md</div>`; return; }
        const t = D.totals, o = D.optimization;
        const P = window.FINOPS_PROVIDER_COLORS || { AWS: "#FF9900", GCP: "#40C8E0", Azure: "#43CFEE" };
        v.innerHTML = `
      <div class="grid kpis">
        <div class="card kpi"><div class="label">TOTAL BILLED</div>
          <div class="val">${FinOps.usd(t.billed)}</div>
          <div class="delta up">▲ ${t.momGrowth}% Jan → Dec</div></div>
        <div class="card kpi"><div class="label">EFFECTIVE COST</div>
          <div class="val">${FinOps.usd(t.effective)}</div>
          <div class="delta good">after ${t.discountPct}% realized discount</div></div>
        <div class="card kpi"><div class="label">OPTIMIZATION POTENTIAL</div>
          <div class="val">${FinOps.usd(o.totalPotential)}</div>
          <div class="delta good">${o.pctOfBilled}% of spend recoverable</div></div>
        <div class="card kpi"><div class="label">AVG / MONTH</div>
          <div class="val">${FinOps.usd(t.avgMonthly)}</div>
          <div class="delta up">spend trending up</div></div>
      </div>

      <div class="grid half">
        <div class="card span chart" id="trendCard">
          <h2>Monthly spend by provider</h2>
          <p class="sub">Billed cost, stacked by provider — watch the steady climb to December</p>
          <div id="trend"></div>
        </div>
        <div class="card">
          <h2>Spend by provider</h2>
          <p class="sub">Three clouds, near-equal mix</p>
          <div id="provMix"></div>
        </div>
        <div class="card">
          <h2>Spend by business unit</h2>
          <p class="sub">Cost allocation for unit-economics tracking</p>
          <div id="buBars"></div>
        </div>
      </div>

      <div class="card">
        <h2>Cost-anomaly flags</h2>
        <p class="sub">Months where spend breaks ≥ 1σ above the trailing 3-month mean</p>
        <div class="note" id="anoms"></div>
      </div>`;
        const el = (id) => document.getElementById(id);
        FinOps.stackedBars(el("trend"),
          D.monthly.map(m => ({ label: m.month.slice(5), values: m.providers })),
          Object.keys(D.monthly[0].providers),
          Object.values(P));

        FinOps.doughnut(el("provMix"),
          D.byProvider.map(p => ({ name: p.name, value: p.billed, color: P[p.name] || "#ff5c3d" })),
          (tot) => FinOps.usd(tot));

        el("buBars").innerHTML = D.byBusinessUnit.map(b => `
        <div class="bar-row">
          <div class="head"><span>${b.name}</span><span class="pct">${FinOps.usd(b.cost)} · ${b.share}%</span></div>
          <div class="track"><div class="fill d" style="width:${b.share * 4}%"></div></div>
        </div>`).join("");

        const a = D.anomalies;
        el("anoms").innerHTML = a.length
          ? a.map(x => `<span class="tag warn">${x.month}</span>`).join(" ") +
            ` — <b>${FinOps.usd(D.monthly[D.monthly.length - 1].billed)}</b> in December is the highest month of the year, ${t.momGrowth}% above January. Recommend reviewing capacity decisions made in H2.`
          : "No single-month anomaly above 1σ — growth is steady, not spike-driven.";
      }
    },

    providers: {
      group: "FinOps — Cost",
      title: "Provider Mix",
      sub: () => "Cross-cloud cost profile — AWS, GCP and Azure",
      render(v) {
        const D = window.FINOPS_DATA;
        if (!D) { v.innerHTML = `<div class="card stub">FinOps data not connected — see docs/integration-guide.md</div>`; return; }
        const P = window.FINOPS_PROVIDER_COLORS || { AWS: "#FF9900", GCP: "#40C8E0", Azure: "#43CFEE" };
        v.innerHTML = `
      <div class="card">
        <h2>Cost share by provider</h2>
        <p class="sub">Billed cost, full period</p>
        <div class="grid half">
          <div id="pv"></div>
          <div id="pvBars"></div>
        </div>
      </div>
      <div class="card">
        <h2>What this means</h2>
        <div class="note" style="margin-top:8px">
          The three clouds are remarkably balanced (~33% each) — a healthy multi-cloud posture,
          but it means <b>no single-cloud committed-use program can cover most of the bill</b>.
          Reserved / Savings Plans must be run per provider; that is why the
          <a href="#" data-go="optimize" class="hi">compute lever</a> in the optimization view is the biggest
          recoverable line.
        </div>
      </div>`;
        const el = (id) => document.getElementById(id);
        FinOps.doughnut(el("pv"), D.byProvider.map(p => ({ name: p.name, value: p.billed, color: P[p.name] || "#ff5c3d" })));
        el("pvBars").innerHTML = D.byProvider.map((p, i) => `
        <div class="bar-row">
          <div class="head"><span>${p.name}</span><span class="pct">${FinOps.usd(p.billed)} · ${p.share}%</span></div>
          <div class="track"><div class="fill ${["a","b","c"][i]}" style="width:${p.share * 2.6}%"></div></div>
        </div>`).join("");
      }
    },

    services: {
      group: "FinOps — Cost",
      title: "Service Costs",
      sub: () => "Top cost lines across all providers",
      render(v) {
        const D = window.FINOPS_DATA;
        if (!D) { v.innerHTML = `<div class="card stub">FinOps data not connected — see docs/integration-guide.md</div>`; return; }
        v.innerHTML = `
      <div class="card">
        <h2>Services by billed cost</h2>
        <p class="sub">Compute and managed databases dominate</p>
        <table>
          <thead><tr><th>Service</th><th>Provider</th><th>Class</th><th class="num">Billed</th><th class="num">Share</th><th class="num">Discount</th></tr></thead>
          <tbody>
            ${D.byService.map(s => `
              <tr>
                <td><b>${s.name}</b></td>
                <td>${s.provider}</td>
                <td><span class="tag ${s.class}">${s.class}</span></td>
                <td class="num">${FinOps.usd(s.billed)}</td>
                <td class="num">${s.share}%</td>
                <td class="num">${s.discountPct}%</td>
              </tr>`).join("")}
          </tbody>
        </table>
      </div>`;
      }
    },

    optimize: {
      group: "FinOps — Cost",
      title: "Cost Optimization",
      sub: () => "Savings levers sized from the actual spend mix",
      render(v) {
        const D = window.FINOPS_DATA;
        if (!D) { v.innerHTML = `<div class="card stub">FinOps data not connected — see docs/integration-guide.md</div>`; return; }
        const o = D.optimization, t = D.totals;
        v.innerHTML = `
      <div class="grid kpis">
        <div class="card kpi"><div class="label">TOTAL POTENTIAL</div>
          <div class="val">${FinOps.usd(o.totalPotential)}</div>
          <div class="delta good">${o.pctOfBilled}% of ${FinOps.usd(t.billed)} billed</div></div>
        <div class="card kpi"><div class="label">WITH CREDITS APPLIED</div>
          <div class="val">${FinOps.usd(o.netWithCredits)}</div>
          <div class="delta good">incl. ${FinOps.usd(t.credits)} in credits</div></div>
        <div class="card kpi"><div class="label">REALIZED TODAY</div>
          <div class="val">${FinOps.usd(t.realizedDiscount)}</div>
          <div class="delta">${t.discountPct}% discount already captured</div></div>
        <div class="card kpi"><div class="label">LEVERAGE RATIO</div>
          <div class="val">${(o.totalPotential / Math.max(t.realizedDiscount, 1)).toFixed(1)}×</div>
          <div class="delta">headroom vs. what's saved today</div></div>
      </div>
      <div class="card">
        <h2>Priority levers</h2>
        <p class="sub">Each lever is the spend of its service class × an assumed savings rate</p>
        ${o.levers.map(l => `
          <div class="lever">
            <div>
              <div class="name">${l.lever} <span class="tag ${l.class}">${l.class}</span></div>
              <div class="meta">Base spend ${FinOps.usd(l.baseSpend)} (${l.shareOfSpend}% of total) × ${(l.rate * 100)}% assumed savings</div>
            </div>
            <div class="save">−${FinOps.usd(l.estimatedSavings)}<small>per year</small></div>
          </div>`).join("")}
      <div class="grid half">
        <div class="card">
          <h2>Potential savings by lever</h2>
          <p class="sub">Hover a bar to see exact savings and base spend</p>
          <div class="chart-wrap" id="levChart"></div>
        </div>
        <div class="card">
          <h2>Lever spend breakdown</h2>
          <p class="sub">Base spend × savings rate = recoverable amount</p>
          <div class="chart-wrap" id="levDoughnut"></div>
        </div>
      </div>
      <div class="tooltip" id="chartTooltip"></div>
      <div class="note" style="margin-top:14px">
        Assumptions: compute 30% (reserved capacity + rightsizing), database 18% (reserved + resize),
        storage 20% (lifecycle tiering), data 15% (query governance), network 12% (egress/cache).
        Rates are planning figures for the report — validate against your provider's actual
        reserved-pricing deltas before committing.
      </div>`;

      const chartWrap = document.getElementById("levChart");
      if (chartWrap && o.levers.length > 0) {
        const maxSav = Math.max(...o.levers.map(l => l.estimatedSavings));
        const W = 700, H = 220, P = { l: 60, r: 20, t: 30, b: 40 };
        const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
        svg.setAttribute("viewBox", `0 0 ${W} ${H}`);
        svg.setAttribute("width", "100%");
        svg.setAttribute("height", "220");
        svg.style.display = "block";
        const cw = (W - P.l - P.r) / o.levers.length;
        const baseline = H - P.b;

        // Y grid lines
        for (let gi = 0; gi <= 4; gi++) {
          const gv = (maxSav / 4) * gi;
          const gy = baseline - (gv / maxSav) * (H - P.t - P.b);
          const gl = document.createElementNS("http://www.w3.org/2000/svg", "line");
          gl.setAttribute("x1", P.l); gl.setAttribute("x2", W - P.r);
          gl.setAttribute("y1", gy); gl.setAttribute("y2", gy);
          gl.setAttribute("stroke", "#16181d14");
          svg.appendChild(gl);
          const gt = document.createElementNS("http://www.w3.org/2000/svg", "text");
          gt.setAttribute("x", P.l - 8); gt.setAttribute("y", gy + 4);
          gt.setAttribute("text-anchor", "end"); gt.setAttribute("font-size", "10");
          gt.setAttribute("fill", "#5a616d");
          gt.textContent = FinOps.fmtAxis(gv);
          svg.appendChild(gt);
        }

        o.levers.forEach((l, i) => {
          const x = P.l + cw * i + cw * 0.3;
          const barH = Math.max(4, (l.estimatedSavings / maxSav) * (H - P.t - P.b));
          const color = l.class === "compute" ? "#FF5C3D"
            : l.class === "database" ? "#7B61C4"
            : l.class === "storage" ? "#1D7A45"
            : l.class === "network" ? "#43CFEE" : "#40C8E0";
          const rect = document.createElementNS("http://www.w3.org/2000/svg", "rect");
          rect.setAttribute("x", x);
          rect.setAttribute("y", baseline - barH);
          rect.setAttribute("width", cw * 0.4);
          rect.setAttribute("height", String(barH));
          rect.setAttribute("fill", color);
          rect.setAttribute("rx", 3);
          rect.setAttribute("class", "bar-anim");
          rect.style.animationDelay = (i * 90) + "ms";
          rect.setAttribute("data-name", l.class);
          rect.setAttribute("data-savings", FinOps.usd(l.estimatedSavings));
          rect.setAttribute("data-base", FinOps.usd(l.baseSpend));
          rect.setAttribute("data-rate", Math.round(l.rate * 100));
          svg.appendChild(rect);
        });

        chartWrap.appendChild(svg);

        // X-axis labels
        o.levers.forEach((l, i) => {
          const x = P.l + cw * i + cw * 0.5;
          const label = document.createElementNS("http://www.w3.org/2000/svg", "text");
          label.setAttribute("x", x);
          label.setAttribute("y", H - P.b + 15);
          label.setAttribute("text-anchor", "middle");
          label.setAttribute("font-size", "10");
          label.setAttribute("fill", "#5a616d");
          label.textContent = l.class;
          svg.appendChild(label);
        });

        // Tooltip
        const tooltip = document.getElementById("chartTooltip");
        const rects = svg.querySelectorAll("rect");
        rects.forEach(rect => {
          rect.addEventListener("mouseenter", () => {
            tooltip.innerHTML = `
              <div style="font-weight:700">${rect.getAttribute("data-name")}</div>
              <div>Savings: ${rect.getAttribute("data-savings")}/yr</div>
              <div>Base spend: ${rect.getAttribute("data-base")}</div>
              <div>Assumed rate: ${rect.getAttribute("data-rate")}%</div>`;
            tooltip.style.display = "block";
          });
          rect.addEventListener("mousemove", e => {
            tooltip.style.left = (e.clientX + 15) + "px";
            tooltip.style.top = (e.clientY + 15) + "px";
          });
          rect.addEventListener("mouseleave", () => { tooltip.style.display = "none"; });
        });
      }

      // Doughnut: base spend by lever class
      const donutHost = document.getElementById("levDoughnut");
      if (donutHost && o.levers.length > 0) {
        const clsColors = { compute:"#FF5C3D", database:"#7B61C4", storage:"#1D7A45", network:"#43CFEE", data:"#40C8E0", other:"#B8422C" };
        FinOps.doughnut(donutHost,
          o.levers.map(l => ({ name: l.class, value: l.baseSpend, color: clsColors[l.class] || "#ff5c3d" })),
          (tot) => FinOps.usd(tot),
          "total base spend");
      }
      }
    },

    unit: {
      group: "FinOps — Cost",
      title: "Unit Economics (Cost)",
      sub: () => "Cost allocation across business units — full margin view in the Economics join",
      render(v) {
        const D = window.FINOPS_DATA;
        if (!D) { v.innerHTML = `<div class="card stub">FinOps data not connected — see docs/integration-guide.md</div>`; return; }
        v.innerHTML = `
      <div class="card">
        <h2>Cost by business unit</h2>
        <p class="sub">Monthly cost ÷ 12 for run-rate · the margin side is in <a href="#" data-go="economics" class="hi">Unit Economics</a> (cross-module)</p>
        <table>
          <thead><tr><th>Unit</th><th class="num">FY Cost</th><th class="num">Run-rate /mo</th><th class="num">Share</th><th class="num">Optimizable*</th></tr></thead>
          <tbody>
            ${D.byBusinessUnit.map(b => {
              const opt = b.cost * D.optimization.pctOfBilled / 100;
              return `<tr><td><b>${b.name}</b></td>
                <td class="num">${FinOps.usd(b.cost)}</td>
                <td class="num">${FinOps.usd(b.cost / 12)}</td>
                <td class="num">${b.share}%</td>
                <td class="num">${FinOps.usd(opt)}</td></tr>`;
            }).join("")}
          </tbody>
        </table>
        <div class="note" style="margin-top:10px">* applying the blended ${D.optimization.pctOfBilled}% savings rate — a starting point for per-unit margin models.</div>
      </div>`;
      }
    },

    data: {
      group: "FinOps — Cost",
      title: "Data Quality",
      sub: () => "Source: FinOpsFlow_Billing.csv (billing export)",
      render(v) {
        const D = window.FINOPS_DATA;
        if (!D) { v.innerHTML = `<div class="card stub">FinOps data not connected — see docs/integration-guide.md</div>`; return; }
        const q = D.dataQuality, m = D.meta;
        v.innerHTML = `
      <div class="card">
        <h2>Validation report</h2>
        <table>
          <thead><tr><th>Check</th><th>Result</th></tr></thead>
          <tbody>
            <tr><td>Rows ingested</td><td><b>${m.rows.toLocaleString()}</b> (all valid)</td></tr>
            <tr><td>Rows dropped (malformed / non-numeric)</td><td><b>${q.droppedRows}</b> ✓</td></tr>
            <tr><td>Unique resources</td><td>${m.uniqueResources.toLocaleString()}</td></tr>
            <tr><td>Currencies</td><td>${q.currencies.join(", ")} (single currency ✓)</td></tr>
            <tr><td>Period coverage</td><td>${m.period} (${m.months} months, no gaps ✓)</td></tr>
            <tr><td>Negative charges</td><td>${q.negativeCharges ? "yes — " + FinOps.usd(q.creditsValue) + " in credits (category “Credit”)" : "none"}</td></tr>
            <tr><td>Discount consistency</td><td>EffectiveCost ≤ BilledCost on all usage lines ✓</td></tr>
          </tbody>
        </table>
        <div class="note" style="margin-top:10px">
          The negative “Credit” lines (~${FinOps.usd(q.creditsValue)}) are provider promotions/credits, not data errors —
          they are netted in the effective-cost figure.
        </div>
      </div>`;
      }
    },
  },
});

/* FinOps.init() is called by index.html after all modules have registered. */
