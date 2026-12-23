/* CRM / Deals module — owned by the CRM teammate.
   Data contract: window.DEALS_DATA
   {
     sample: false,            // set true while using placeholder data
     period: "2025-01 .. 2025-12",
     totals: { dealsClosed: 0, pipelineValue: 0, valueClosed: 0 },
     monthly: { labels: ["01",...,"12"], value: [12 month closed-value numbers] },
     byUnit: [ { name, deals, avgDealValue } x5 ]   // names MUST match the
     // BusinessUnit values in FinOpsFlow_Billing.csv for the Economics join
   }
   Replace this file's data with the real CRM export, or have their pipeline
   emit data/deals.js that assigns window.DEALS_DATA. Keep the same keys. */
FinOps.register({
  id: "deals",
  label: "CRM / Deals",
  connected: !!(window.DEALS_DATA && !window.DEALS_DATA.sample),
  group: "CRM — Deals",
  kpis() {
    const D = window.DEALS_DATA;
    if (!D) return [];
    return [
      { label: "DEALS CLOSED FY", value: D.totals.dealsClosed.toLocaleString() + (D.sample ? " (sample)" : ""), sub: `pipeline ${FinOps.usd(D.totals.pipelineValue)}` },
      { label: "VALUE CLOSED", value: FinOps.usd(D.totals.valueClosed) + (D.sample ? " (sample)" : ""), sub: `${FinOps.usd(D.totals.valueClosed / D.totals.dealsClosed)}/deal avg` },
    ];
  },
  views: {
    deals: {
      group: "CRM — Deals",
      title: "Deals",
      sub: () => {
        const D = window.DEALS_DATA;
        return D ? `${D.period}${D.sample ? " · SAMPLE FIXTURE — replace with the CRM export" : ""}` : "module data not connected";
      },
      render(v) {
        const D = window.DEALS_DATA;
        if (!D) { v.innerHTML = `<div class="card stub">Deals data not connected. Provide window.DEALS_DATA — shape documented at the top of modules/deals.js and in docs/integration-guide.md</div>`; return; }
        v.innerHTML = `
      <div class="grid kpis">
        <div class="card kpi"><div class="label">DEALS CLOSED</div>
          <div class="val">${D.totals.dealsClosed}</div>
          <div class="delta">${D.sample ? "sample fixture" : "FY total"}</div></div>
        <div class="card kpi"><div class="label">VALUE CLOSED</div>
          <div class="val">${FinOps.usd(D.totals.valueClosed)}</div>
          <div class="delta">${FinOps.usd(D.totals.valueClosed / D.totals.dealsClosed)} avg deal</div></div>
        <div class="card kpi"><div class="label">PIPELINE</div>
          <div class="val">${FinOps.usd(D.totals.pipelineValue)}</div>
          <div class="delta muted">open, all stages</div></div>
        <div class="card kpi"><div class="label">BEST MONTH</div>
          <div class="val">${FinOps.usd(Math.max(...D.monthly.value))}</div>
          <div class="delta muted">${D.monthly.labels[D.monthly.value.indexOf(Math.max(...D.monthly.value))]}</div></div>
      </div>
      <div class="grid half">
        <div class="card chart">
          <h2>Monthly closed value</h2>
          <p class="sub">${D.sample ? "Sample fixture — the shape is what matters" : "CRM export"}</p>
          <div id="dm"></div>
        </div>
        <div class="card">
          <h2>Deals by business unit</h2>
          <p class="sub">Feed for the <a href="#" data-go="economics" class="hi">Unit Economics</a> join</p>
          <div id="du"></div>
        </div>
      </div>
      ${D.sample ? `<div class="card stub" style="margin-top:0"><b>⚠ Sample fixture.</b> This placeholder exists so the cross-module join view works before the real CRM data lands. Replace it per docs/integration-guide.md.</div>` : ""}`;
        const el = (id) => document.getElementById(id);
        FinOps.stackedBars(el("dm"),
          D.monthly.labels.map((lb, i) => ({ label: lb, values: { value: D.monthly.value[i] } })),
          ["value"], ["#1d7a45"]);
        const maxD = Math.max(...D.byUnit.map(u => u.deals));
        el("du").innerHTML = D.byUnit.map(u => `
        <div class="bar-row">
          <div class="head"><span>${u.name}</span><span class="pct">${u.deals} deals/mo · ${FinOps.usd(u.avgDealValue)} avg</span></div>
          <div class="track"><div class="fill d" style="width:${100 * u.deals / maxD}%"></div></div>
        </div>`).join("");
      }
    },
  },
});
