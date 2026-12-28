/* Scenario planner — editable what-if model.
   Drag the sliders: deals, avg deal value, monthly cost and every
   optimization rate are editable; all derived figures and both charts
   recalculate and the bars smoothly glide to their new values. */
FinOps.register({
  id: "scenario",
  label: "Scenario Planner",
  connected: !!window.FINOPS_DATA,
  group: "FinOps — What-if",
  kpis() {
    if (!window.FINOPS_DATA) return [];
    const t = window.FINOPS_DATA.totals;
    return [{ label: "SCENARIO PLANNER", value: "live", sub: "edit deals · cost · rates", cls: "good" }];
  },
  views: {
    scenario: {
      group: "FinOps — What-if",
      title: "Scenario Planner",
      sub: () => "Editable what-if model — move a slider and watch the numbers and bars glide to the new values",
      render(v) {
        const D = window.FINOPS_DATA;
        if (!D) { v.innerHTML = `<div class="card stub">FinOps data not connected — see docs/integration-guide.md</div>`; return; }

        // baseline state from the real data
        const lev = D.optimization.levers;
        const clsBaseMo = {};
        lev.forEach(l => { clsBaseMo[l.class] = l.baseSpend / 12; });
        const S = {
          deals: 30,                       // deals closed / month
          avgDeal: 40000,                   // avg deal value
          costMo: Math.round(D.totals.billed / 12),
          rates: {},
        };
        lev.forEach(l => { S.rates[l.class] = Math.round(l.rate * 100); });
        const rateClasses = lev.map(l => l.class);

        // derived figures
        const calc = () => {
          const revenue = S.deals * S.avgDeal;
          const savings = rateClasses.reduce((s, c) => s + (clsBaseMo[c] || 0) * (S.rates[c] / 100), 0);
          return {
            revenue,
            margin: revenue - S.costMo,
            marginPct: revenue ? (revenue - S.costMo) / revenue * 100 : 0,
            marginPerDeal: S.deals ? (revenue - S.costMo) / S.deals : 0,
            savings,
            breakEven: S.avgDeal ? S.costMo / S.avgDeal : 0,
            netAfterSavings: S.costMo - savings,
          };
        };

        v.innerHTML = `
      <div class="card">
        <h2>Editable assumptions</h2>
        <p class="sub">Every figure below recalculates the derived KPIs and the charts live</p>
        <div class="scn">
          <div class="scn-field">
            <div class="lbl"><span>Deals closed / month</span><output id="oDeals"></output></div>
            <input type="range" id="rDeals" min="1" max="100" step="1" value="${S.deals}">
          </div>
          <div class="scn-field">
            <div class="lbl"><span>Avg deal value (${FinOps.usd(1000)}/k)</span><output id="oAvgDeal"></output></div>
            <input type="range" id="rAvgDeal" min="5" max="200" step="1" value="${Math.round(S.avgDeal / 1000)}">
          </div>
          <div class="scn-field">
            <div class="lbl"><span>Monthly billed cost</span><output id="oCost"></output></div>
            <input type="range" id="rCost" min="0" max="${Math.round(D.totals.billed * 2 / 12)}" step="${Math.round(D.totals.billed / 240)}" value="${S.costMo}">
          </div>
          <div class="scn-field">
            <div class="lbl"><span>Blended savings rate (moves all levers)</span><output id="oAll"></output></div>
            <input type="range" id="rAll" min="0" max="60" step="1" value="0">
          </div>
        </div>
        <div style="margin-top:16px">
          <div class="lbl" style="font-size:12px;font-weight:600;margin-bottom:8px">Per-lever savings rates</div>
          <div class="rate-grid" id="rateGrid"></div>
        </div>
      </div>

      <div class="grid kpis">
        <div class="card kpi"><div class="label">MONTHLY REVENUE</div>
          <div class="val" id="vRev">—</div><div class="delta" id="dRev"></div></div>
        <div class="card kpi"><div class="label">GROSS MARGIN</div>
          <div class="val" id="vMargin">—</div><div class="delta" id="dMargin"></div></div>
        <div class="card kpi"><div class="label">SAVINGS / MONTH</div>
          <div class="val" id="vSave">—</div><div class="delta good">across ${rateClasses.length} levers</div></div>
        <div class="card kpi"><div class="label">BURN AFTER SAVINGS</div>
          <div class="val" id="vBurn">—</div><div class="delta" id="dBurn"></div></div>
      </div>

      <div class="grid half">
        <div class="card">
          <h2>Monthly savings by lever</h2>
          <p class="sub">Bars glide to the new value as you move the rate sliders</p>
          <div id="saveChart"></div>
        </div>
        <div class="card">
          <h2>Revenue vs. cost vs. margin</h2>
          <p class="sub">Move the deals / value / cost sliders — all three bars animate</p>
          <div id="flowChart"></div>
        </div>
      </div>

      <div class="card">
        <h2>Derived economics</h2>
        <div class="note" id="derived"></div>
        <div style="display:flex;gap:10px;margin-top:12px;flex-wrap:wrap">
          <button class="btn ghost" id="resetBtn">Reset to data baselines</button>
          <button class="btn" id="exportBtn">Export scenario (JSON)</button>
        </div>
      </div>`;

        const el = (id) => document.getElementById(id);
        const rates = {};
        rateClasses.forEach((c, i) => {
          const row = document.createElement("div");
          row.className = "scn-field";
          row.innerHTML = `<div class="lbl"><span>${c} rate</span><output id="oR${i}"></output></div>
            <input type="range" id="rR${i}" min="0" max="60" step="1" value="${S.rates[c]}">`;
          el("rateGrid").appendChild(row);
          rates[c] = el("rR" + i);
        });

        // animated charts (bars move instead of redrawing)
        const saveChart = FinOps.animatedBars(el("saveChart"),
          rateClasses.map((c, i) => ({ label: c, value: (clsBaseMo[c] || 0) * S.rates[c] / 100 })),
          { colors: ["#FF5C3D", "#7B61C4", "#1D7A45", "#43CFEE", "#40C8E0"] });
        const flowChart = FinOps.animatedBars(el("flowChart"),
          [{ label: "revenue", value: 0 }, { label: "cost", value: 0 }, { label: "margin", value: 0 }],
          { colors: ["#1D7A45", "#FF5C3D", "#7B61C4"] });

        const prev = {};
        function setMoney(id, to) {
          const from = prev[id] != null ? prev[id] : 0;
          prev[id] = to;
          const node = el(id);
          if (from === to) { node.textContent = FinOps.money(to); return; }
          FinOps.tween(from, to, x => { node.textContent = FinOps.money(x); });
        }

        function refresh() {
          S.deals = +el("rDeals").value;
          S.avgDeal = +el("rAvgDeal").value * 1000;
          S.costMo = +el("rCost").value;
          const allShift = +el("rAll").value;
          rateClasses.forEach((c, i) => {
            S.rates[c] = Math.min(100, Math.max(0, +rates[c].value + allShift));
            el("oR" + i).textContent = S.rates[c] + "%";
          });
          el("oDeals").textContent = S.deals;
          el("oAvgDeal").textContent = FinOps.money(S.avgDeal);
          el("oCost").textContent = FinOps.money(S.costMo);
          el("oAll").textContent = allShift ? "+" + allShift + " pts" : "—";

          const d = calc();
          setMoney("vRev", d.revenue);
          setMoney("vMargin", Math.max(0, d.margin));
          setMoney("vSave", d.savings);
          setMoney("vBurn", Math.max(0, d.netAfterSavings));
          el("dRev").textContent = `${S.deals} × ${FinOps.money(S.avgDeal)}/deal`;
          el("dMargin").textContent = `${d.marginPct.toFixed(0)}% · ${FinOps.money(d.marginPerDeal)}/deal`;
          el("dBurn").textContent = `cost ${FinOps.money(S.costMo)} − savings`;

          saveChart.set(rateClasses.map(c => ({ label: c, value: (clsBaseMo[c] || 0) * S.rates[c] / 100 })));
          flowChart.set([
            { label: "revenue", value: d.revenue },
            { label: "cost", value: S.costMo },
            { label: "margin", value: Math.max(0, d.margin) },
          ]);

          el("derived").innerHTML =
            `Break-even at the current deal mix: <b class="hi">${d.breakEven.toFixed(1)} deals/mo</b> cover the monthly cost. ` +
            `Annual run-rate: revenue ${FinOps.money(d.revenue * 12)} · cost ${FinOps.money(S.costMo * 12)} · ` +
            `recoverable savings ${FinOps.money(d.savings * 12)} (${Math.round(100 * d.savings / Math.max(1, S.costMo))}% of cost). ` +
            `${d.margin >= 0 ? `<b class="good">Scenario is margin-positive</b> at these assumptions.` :
               `<b class="warn">Scenario is margin-negative</b> — raise deal velocity or apply more levers.`}`;
        }

        const inputs = [el("rDeals"), el("rAvgDeal"), el("rCost"), el("rAll"), ...rateClasses.map((c, i) => rates[c])];
        inputs.forEach(inp => inp.addEventListener("input", refresh));
        el("resetBtn").addEventListener("click", () => {
          el("rDeals").value = 30; el("rAvgDeal").value = 40;
          el("rCost").value = Math.round(D.totals.billed / 12);
          el("rAll").value = 0;
          rateClasses.forEach((c, i) => { rates[c].value = S.rates[c] = Math.round(lev.find(l => l.class === c).rate * 100); });
          refresh();
        });

        el("exportBtn").addEventListener("click", () => {
          const d = calc();
          const payload = {
            source: "FinOpsFlow scenario planner",
            period: D.meta.period,
            assumptions: { deals_per_month: S.deals, avg_deal_value: S.avgDeal,
              monthly_billed_cost: S.costMo, savings_rates_pct: { ...S.rates } },
            results: { monthly_revenue: d.revenue, gross_margin: d.margin,
              margin_pct: +d.marginPct.toFixed(1), margin_per_deal: +d.marginPerDeal.toFixed(0),
              monthly_savings: +d.savings.toFixed(0), net_cost_after_savings: +d.netAfterSavings.toFixed(0),
              break_even_deals_per_month: +d.breakEven.toFixed(2) },
          };
          const blob = new Blob([JSON.stringify(payload, null, 2)], { type: "application/json" });
          const a = document.createElement("a");
          a.href = URL.createObjectURL(blob);
          a.download = "finops_scenario.json";
          a.click();
          URL.revokeObjectURL(a.href);
        });

        refresh();
      },
    },
  },
});
