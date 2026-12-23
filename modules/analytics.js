/* Analytics module — owned by the analytics teammate.
   Data contract: window.ANALYTICS_DATA
   {
     sample: false,
     period: "2025-01 .. 2025-12",
     byUnit: [ { name, mrr, churn, nps } x5 ]   // names must match
     // BusinessUnit values in the billing CSV so Economics can join
   }
   Replace the sample fixture with the real numbers when the analytics
   pipeline lands; keep the same keys. */
FinOps.register({
  id: "analytics",
  label: "Analytics",
  connected: !!(window.ANALYTICS_DATA && !window.ANALYTICS_DATA.sample),
  group: "Analytics",
  kpis() {
    const D = window.ANALYTICS_DATA;
    if (!D) return [];
    return [
      { label: "NET MRR", value: FinOps.usd(D.mrrNet) + (D.sample ? " (sample)" : ""), sub: `${D.mrrGrowth}% growth` },
      { label: "AVG CHURN", value: D.churnAvg + "%" + (D.sample ? " (sample)" : ""), sub: `${D.churnAvg < 5 ? "healthy" : "watch"} vs 5% target`, cls: D.churnAvg < 5 ? "good" : "warn" },
    ];
  },
  views: {
    analytics: {
      group: "Analytics",
      title: "Account Analytics",
      sub: () => {
        const D = window.ANALYTICS_DATA;
        return D ? `${D.period}${D.sample ? " · SAMPLE FIXTURE — replace with the analytics export" : ""}` : "module data not connected";
      },
      render(v) {
        const D = window.ANALYTICS_DATA;
        if (!D) { v.innerHTML = `<div class="card stub">Analytics data not connected. Provide window.ANALYTICS_DATA — shape documented at the top of modules/analytics.js and in docs/integration-guide.md</div>`; return; }
        v.innerHTML = `
      <div class="grid half">
        <div class="card">
          <h2>MRR by business unit</h2>
          <p class="sub">${D.sample ? "Sample fixture" : "Analytics export"}</p>
          <div id="am"></div>
        </div>
        <div class="card">
          <h2>Churn & NPS by unit</h2>
          <table>
            <thead><tr><th>Unit</th><th class="num">MRR</th><th class="num">Churn</th><th class="num">NPS</th></tr></thead>
            <tbody>
              ${D.byUnit.map(u => `
                <tr><td><b>${u.name}</b></td>
                  <td class="num">${FinOps.usd(u.mrr)}</td>
                  <td class="num ${u.churn > 5 ? "warn" : "good"}">${u.churn}%</td>
                  <td class="num">${u.nps}</td></tr>`).join("")}
            </tbody>
          </table>
          <div class="note" style="margin-top:10px">Churn > 5% is flagged — pair it with <a href="#" data-go="economics" class="hi">Unit Economics</a> cost-per-deal to see whether the account is worth the retention spend.</div>
        </div>
      </div>
      ${D.sample ? `<div class="card stub" style="margin-top:0"><b>⚠ Sample fixture.</b> Replace per docs/integration-guide.md.</div>` : ""}`;
        const el = (id) => document.getElementById(id);
        const maxM = Math.max(...D.byUnit.map(u => u.mrr));
        el("am").innerHTML = D.byUnit.map(u => `
        <div class="bar-row">
          <div class="head"><span>${u.name}</span><span class="pct">${FinOps.usd(u.mrr)} MRR</span></div>
          <div class="track"><div class="fill c" style="width:${100 * u.mrr / maxM}%"></div></div>
        </div>`).join("");
      }
    },
  },
});
