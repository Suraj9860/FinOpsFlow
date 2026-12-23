/* Upload / data-pipeline module.
   Lets anyone drop a billing CSV into the running dashboard: it validates
   the schema, re-runs the full analysis + cost-optimization model in the
   browser (same contract as analyze.py), and refreshes every FinOps view,
   the shared KPI strip and the Unit Economics join. */
(function () {
  "use strict";

  const SERVICE_CLASS = {};
  ["EC2", "Virtual Machines", "Compute Engine", "Lambda", "Functions", "Cloud Run"].forEach(s => SERVICE_CLASS[s] = "compute");
  ["S3", "Cloud Storage", "Blob Storage"].forEach(s => SERVICE_CLASS[s] = "storage");
  ["RDS", "Azure SQL", "Cloud SQL"].forEach(s => SERVICE_CLASS[s] = "database");
  ["CloudFront", "Virtual Network"].forEach(s => SERVICE_CLASS[s] = "network");
  SERVICE_CLASS["BigQuery"] = "data";

  const LEVER = {
    compute:  { label: "Reserved / Savings Plans + rightsizing", rate: 0.30 },
    storage:  { label: "Lifecycle tiering to cold storage",       rate: 0.20 },
    database: { label: "Reserved capacity + instance rightsizing", rate: 0.18 },
    network:  { label: "Caching + egress deduplication",          rate: 0.12 },
    data:     { label: "Query cost governance + partitioning",    rate: 0.15 },
  };
  const r2 = (x) => Math.round((x + 1e-9) * 100) / 100;

  // Exchange rate: USD to INR (approx). Can be overridden via window.INR_RATE
  const INR_RATE = window.INR_RATE || 83.5;

  const REQUIRED = ["ChargePeriodStart", "ProviderName", "ServiceName", "RegionName",
    "ResourceId", "BillingCurrency", "BilledCost", "EffectiveCost", "ChargeCategory", "BusinessUnit"];

  /* ---- CSV parse + validation ----------------------------------------- */
  function parseCSV(text) {
    const lines = text.split(/\r?\n/).filter(l => l.trim() !== "");
    const report = { ok: true, errors: [], warnings: [] };
    if (lines.length < 2) { report.ok = false; report.errors.push("File is empty or has no data rows."); return report; }

    const header = lines[0].split(",").map(h => h.trim());
    const idx = {};
    REQUIRED.forEach(c => { idx[c] = header.findIndex(h => h.toLowerCase() === c.toLowerCase()); });
    const missing = REQUIRED.filter(c => idx[c] === -1);
    if (missing.length) {
      report.ok = false;
      report.errors.push("Missing column(s): " + missing.join(", ") + ". The export must contain: " + REQUIRED.join(", "));
      return report;
    }

    const get = (row, c) => row[idx[c]];
    let rows = 0, bad = 0, credits = 0;
    const currencies = new Set(), months = new Set(), resources = new Set();
    const dateRe = /^\d{4}-\d{2}/;

    for (let i = 1; i < lines.length; i++) {
      const cells = lines[i].split(",");
      if (cells.length < REQUIRED.length) { bad++; continue; }
      const b = parseFloat(get(cells, "BilledCost"));
      const e = parseFloat(get(cells, "EffectiveCost"));
      if (!isFinite(b) || !isFinite(e)) { bad++; continue; }
      if (!dateRe.test(get(cells, "ChargePeriodStart") || "")) { bad++; continue; }
      rows++;
      currencies.add(get(cells, "BillingCurrency"));
      months.add(get(cells, "ChargePeriodStart").slice(0, 7));
      resources.add(get(cells, "ResourceId"));
      if (b < 0) credits += -b;
    }
    report.rows = rows; report.bad = bad; report.currencies = [...currencies];
    report.months = [...months].sort(); report.uniqueResources = resources.size;
    if (rows === 0) { report.ok = false; report.errors.push("No valid data rows could be parsed."); return report; }
    if (bad > 0) report.warnings.push(bad + " row(s) skipped (malformed numbers or dates).");
    if (currencies.size > 1) report.warnings.push("Multiple currencies present: " + [...currencies].join(", ") + " — totals are summed as-is.");
    if (months.size < 2) report.warnings.push("Only one month of data — monthly trend and anomaly detection need 2+ months.");
    return report;
  }

  /* ---- analysis (mirrors analyze.py's output contract) ------------------ */
  function buildSummary(text, sourceName, validation) {
    const lines = text.split(/\r?\n/).filter(l => l.trim() !== "");
    const header = lines[0].split(",").map(h => h.trim());
    const I = {}; REQUIRED.forEach(c => { I[c] = header.findIndex(h => h.toLowerCase() === c.toLowerCase()); });
    const G = (row, c) => row[I[c]] || "";

    let billed = 0, eff = 0, credits = 0;
    const monthly = {}, provider = {}, region = {}, bu = {}, category = {};
    const service = {}, pm = {}, months = new Set(), currencies = new Set(), resources = new Set();

    for (let i = 1; i < lines.length; i++) {
      const cells = lines[i].split(",");
      if (cells.length < REQUIRED.length) continue;
      const b = parseFloat(G(cells, "BilledCost")), e = parseFloat(G(cells, "EffectiveCost"));
      if (!isFinite(b) || !isFinite(e)) continue;
      const prov = G(cells, "ProviderName"), svc = G(cells, "ServiceName");
      const m = G(cells, "ChargePeriodStart").slice(0, 7);
      months.add(m); currencies.add(G(cells, "BillingCurrency")); resources.add(G(cells, "ResourceId"));
      monthly[m] = (monthly[m] || 0) + b;
      provider[prov] = (provider[prov] || 0) + b;
      (pm[prov] = pm[prov] || {})[m] = ((pm[prov] || {})[m] || 0) + b;
      region[G(cells, "RegionName")] = (region[G(cells, "RegionName")] || 0) + b;
      bu[G(cells, "BusinessUnit")] = (bu[G(cells, "BusinessUnit")] || 0) + b;
      category[G(cells, "ChargeCategory")] = (category[G(cells, "ChargeCategory")] || 0) + b;
      if (!service[svc]) service[svc] = { b: 0, e: 0, provider: prov };
      service[svc].b += b; service[svc].e += e;
      billed += b;
      eff += e;
      if (b < 0) credits += -b;
    }

    const ms = [...months].sort();
    const share = (v) => r2(100 * v / billed);
    const dist = (d) => Object.entries(d).sort((a, b) => b[1] - a[1])
      .map(([name, v]) => ({ name, billed: r2(v), share: share(v) }));

    const serviceOut = Object.entries(service)
      .map(([name, s]) => ({ name, provider: s.provider, class: SERVICE_CLASS[name] || "other",
        billed: r2(s.b), effective: r2(s.e), share: share(s.b),
        discountPct: s.b ? r2(100 * (s.b - s.e) / s.b) : 0 }))
      .sort((a, b) => b.billed - a.billed);

    // provider colors: stable palette, one per provider
    const palette = ["#FF9900", "#40C8E0", "#43CFEE", "#1D7A45", "#7B61C4", "#B8422C"];
    window.FINOPS_PROVIDER_COLORS = {};
    dist({ ...provider }).forEach((p, i) => { window.FINOPS_PROVIDER_COLORS[p.name] = palette[i % palette.length]; });

    // anomalies: month vs trailing 3-month mean
    const anomalies = [];
    const vals = ms.map(m => monthly[m] || 0);
    for (let i = 3; i < vals.length; i++) {
      const prior = vals.slice(i - 3, i);
      const mean = prior.reduce((a, c) => a + c, 0) / 3;
      const std = Math.sqrt(prior.reduce((a, c) => a + (c - mean) ** 2, 0) / 3) || 1;
      const z = (vals[i] - mean) / std;
      if (Math.abs(z) > 1.0) anomalies.push({ month: ms[i], z: r2(z), momPct: r2(100 * (vals[i] - vals[i - 1]) / vals[i - 1]) });
    }

    // optimization model
    const classSpend = {};
    Object.keys(SERVICE_CLASS).forEach(s => {
      const cls = SERVICE_CLASS[s];
      classSpend[cls] = (classSpend[cls] || 0) + (service[s] ? service[s].b : 0);
    });
    const levers = ["compute", "database", "storage", "network", "data"].filter(c => classSpend[c] > 0)
      .map(c => ({ class: c, lever: LEVER[c].label, baseSpend: r2(classSpend[c]),
        rate: LEVER[c].rate, estimatedSavings: r2(classSpend[c] * LEVER[c].rate),
        shareOfSpend: share(classSpend[c]) }))
      .sort((a, b) => b.estimatedSavings - a.estimatedSavings);
    const totalPotential = r2(levers.reduce((s, l) => s + l.estimatedSavings, 0));

    const vFirst = vals[0], vLast = vals[vals.length - 1];
    // INR conversion (approx 1 USD = 83.5 INR, overridable via window.INR_RATE)
    const inrBilled = r2(billed * INR_RATE);
    const inrEffective = r2(eff * INR_RATE);
    const inrSavings = r2((billed - eff) * INR_RATE);
    const inrPotential = r2(totalPotential * INR_RATE);
    const inrCredits = r2(credits * INR_RATE);

    return {
      meta: {
        currency: [...currencies].join("/"),
        inrRate: INR_RATE,
        period: ms[0] + " .. " + ms[ms.length - 1],
        months: ms.length, rows: validation.rows, droppedRows: validation.bad,
        uniqueResources: resources.size, source: sourceName, uploaded: true,
      },
      totals: {
        billed: r2(billed), effective: r2(eff),
        realizedDiscount: r2(billed - eff),
        discountPct: r2(100 * (billed - eff) / billed),
        credits: r2(credits),
        avgMonthly: r2(billed / ms.length),
        momGrowth: isFinite(vLast / vFirst) ? r2(100 * (vLast - vFirst) / vFirst) : 0,
        inrBilled, inrEffective, inrSavings, inrPotential, inrCredits,
      },
      byProvider: dist(provider),
      byService: serviceOut,
      byRegion: dist(region),
      byBusinessUnit: dist(bu).map(x => ({ ...x, cost: x.billed })),
      byCategory: dist(category),
      monthly: ms.map(m => ({ month: m, billed: r2(monthly[m] || 0),
        providers: Object.fromEntries(Object.keys(pm).sort().map(p => [p, r2(pm[p][m] || 0)])) })),
      anomalies,
      optimization: {
        levers, totalPotential,
        netWithCredits: r2(totalPotential + credits),
        pctOfBilled: share(totalPotential),
        assumptions: Object.fromEntries(Object.keys(LEVER).map(k => [k, { rate: LEVER[k].rate, label: LEVER[k].label }])),
      },
      dataQuality: {
        currencies: [...currencies].sort(),
        negativeCharges: credits > 0, creditsValue: r2(credits),
        droppedRows: validation.bad, rowCount: validation.rows,
      },
    };
  }

  /* ---- built-in sample CSV (proves the pipeline without needing a file) - */
  function sampleCSV() {
    let seed = 42;
    const rnd = () => (seed = (seed * 1103515245 + 12345) % 2147483648) / 2147483648;
    const SVC = [
      { n: "EC2", p: "AWS", u: [2.1, 4.4], disc: true },  { n: "RDS", p: "AWS", u: [3.2, 6.1] },
      { n: "S3", p: "AWS", u: [0.4, 0.9] },              { n: "CloudFront", p: "AWS", u: [0.3, 0.8] },
      { n: "Virtual Machines", p: "Azure", u: [2.0, 4.2], disc: true }, { n: "Azure SQL", p: "Azure", u: [3.0, 5.6] },
      { n: "Blob Storage", p: "Azure", u: [0.4, 0.8] },  { n: "Virtual Network", p: "Azure", u: [0.2, 0.6] },
      { n: "Compute Engine", p: "GCP", u: [2.0, 4.1], disc: true },  { n: "Cloud SQL", p: "GCP", u: [2.8, 5.2] },
      { n: "Cloud Storage", p: "GCP", u: [0.4, 0.9] },   { n: "BigQuery", p: "GCP", u: [1.5, 3.0] },
    ];
    const REG = ["US East", "US West", "Europe West", "Asia South"];
    const BU = ["Engineering", "Product", "Operations", "Analytics", "Shared Services"];
    const out = ["ChargePeriodStart,ProviderName,ServiceName,RegionName,ResourceId,BillingCurrency,BilledCost,EffectiveCost,ChargeCategory,BusinessUnit"];
    for (let mi = 0; mi < 12; mi++) {
      const m = "2025-" + String(mi + 1).padStart(2, "0");
      const growth = 1 + mi * 0.04;
      SVC.forEach((s, si) => {
        const perDay = s.u[0] + rnd() * (s.u[1] - s.u[0]);
        for (let d = 1; d <= 28; d++) for (let r = 0; r < 6; r++) {
          const billed = r2(perDay * growth * (0.6 + rnd() * 0.9));
          const eff = s.disc ? r2(billed * 0.92) : billed;
          out.push(`${m}-${String(d).padStart(2, "0")},${s.p},${s.n},${REG[(si + r) % 4]},${s.p.slice(0, 3).toUpperCase()}-${si}-${r},USD,${billed},${eff},Usage,${BU[(si + r + mi) % 5]}`);
        }
        if (mi % 2 === 0) out.push(`${m}-01,${s.p},Credit Note,${REG[0]},CR-${si}-x,USD,-${r2(50 + rnd() * 100)},0,Credit,Shared Services`);
      });
    }
    return out.join("\n");
  }

  /* ---- pipeline ---------------------------------------------------------- */
  const original = window.FINOPS_DATA ? JSON.parse(JSON.stringify(window.FINOPS_DATA)) : null;
  let activeSource = original ? "generated (analyze.py)" : "none";
  let lastValidation = null;

  function refreshChrome() {
    const D = window.FINOPS_DATA;
    const p = document.getElementById("periodPill"), rr = document.getElementById("rowsPill");
    if (D && p && rr) {
      p.textContent = D.meta.period;
      rr.textContent = D.meta.rows.toLocaleString() + " lines";
    }
    if (typeof FinOps.syncChrome === "function") FinOps.syncChrome();
  }

  function applyCSV(text, sourceName, sampleFlag) {
    const v = parseCSV(text);
    lastValidation = v;
    if (!v.ok) return { ok: false, report: v };
    window.FINOPS_DATA = buildSummary(text, sourceName, v);
    if (sampleFlag) window.FINOPS_DATA.meta.sample = true;
    activeSource = sampleFlag ? "built-in sample CSV" : "uploaded: " + sourceName;
    refreshChrome();
    // re-run the current view so charts animate in with the new data
    const current = document.querySelector(".nav-item.active")?.dataset.view || "overview";
    if (typeof FinOps.go === "function") FinOps.go(current);
    return { ok: true, report: v };
  }

  function restoreOriginal() {
    if (!original) return;
    window.FINOPS_DATA = JSON.parse(JSON.stringify(original));
    activeSource = "generated (analyze.py)";
    refreshChrome();
  }

  /* small public hook — also used for scripted data swaps */
  window.FINOPS_PIPELINE = { parseCSV, applyCSV, restoreOriginal, sampleCSV };

  /* ---- view -------------------------------------------------------------- */
  FinOps.register({
    id: "upload",
    label: "Data Import",
    connected: true,
    group: "Data Pipeline",
    views: {
      upload: {
        group: "Data Pipeline",
        title: "Upload CSV",
        sub: () => "Drop any billing export — charts + cost optimization rebuild live",
        render(v) {
          const D = window.FINOPS_DATA;
          v.innerHTML = `
        <div class="card">
          <h2>Import a billing CSV</h2>
          <p class="sub">Same 10 columns as FinOpsFlow_Billing.csv · runs fully in your browser · nothing is uploaded anywhere</p>
          <div class="dropzone" id="dz">
            <input type="file" id="csvFile" accept=".csv,text/csv">
            <div class="dz-body">
              <b>Click to browse</b> or drag &amp; drop a .csv here
            </div>
          </div>
          <div id="report"></div>
          <div class="row-actions">
            <button class="btn" id="applyBtn" disabled>Apply to dashboard</button>
            <button class="btn ghost" id="restoreBtn" ${original ? "" : "disabled"}>Restore original data</button>
          </div>
        </div>

        <div class="grid half">
          <div class="card">
            <h2>Active dataset</h2>
            <p class="sub">What every FinOps view, the KPI strip and the Unit Economics join are showing now</p>
            <div class="note">
              ${D ? `
                <b>${activeSource}</b><br>
                ${D.meta.period} · ${D.meta.rows.toLocaleString()} lines · ${D.meta.currency} · ₹ rate ${D.meta.inrRate}<br>
                Billed ${FinOps.usd(D.totals.billed)} · ₹ ${FinOps.usd(D.totals.inrBilled)} · potential ${FinOps.usd(D.optimization.totalPotential)} · ₹ ${FinOps.usd(D.optimization.totalPotential * D.meta.inrRate)}
              ` : "No FinOps data loaded"}
            </div>
          </div>
          <div class="card">
            <h2>No file handy?</h2>
            <p class="sub">Generate a ~24,000-row sample through the exact same pipeline</p>
            <button class="btn" id="sampleBtn">Load built-in sample CSV</button>
          </div>
        </div>`;

          let pending = null; // {text, name}
          const file = document.getElementById("csvFile");
          const dz = document.getElementById("dz");
          const report = document.getElementById("report");
          const applyBtn = document.getElementById("applyBtn");

          const load = (f) => {
            pending = null;
            applyBtn.disabled = true;
            report.innerHTML = `<div class="note">Reading <b>${f.name}</b>…</div>`;
            const reader = new FileReader();
            reader.onload = () => {
              pending = { text: reader.result, name: f.name };
              const v2 = parseCSV(pending.text);
              lastValidation = v2;
              if (!v2.ok) {
                report.innerHTML = `<div class="note warn"><b>✗ ${f.name}</b><br>${v2.errors.join("<br>")}</div>`;
                return;
              }
              applyBtn.disabled = false;
              report.innerHTML = `
                <div class="note">
                  <b>✓ ${f.name} validated</b> — ${v2.rows.toLocaleString()} rows, period ${v2.months[0]}..${v2.months[v2.months.length - 1]},
                  ${v2.currencies.join("/")}, ${v2.uniqueResources.toLocaleString()} resources
                  ${v2.warnings.map(w => `<br><span class="warn">⚠ ${w}</span>`).join("")}
                </div>`;
            };
            reader.readAsText(f);
          };

          file.addEventListener("change", () => file.files[0] && load(file.files[0]));
          dz.addEventListener("dragover", e => { e.preventDefault(); dz.classList.add("over"); });
          dz.addEventListener("dragleave", () => dz.classList.remove("over"));
          dz.addEventListener("drop", e => {
            e.preventDefault(); dz.classList.remove("over");
            const f = e.dataTransfer.files[0];
            if (f) load(f);
          });

          applyBtn.addEventListener("click", () => {
            const res = applyCSV(pending.text, pending.name, false);
            if (res.ok) {
              report.innerHTML = `<div class="note good"><b>✓ Applied.</b> All FinOps views, the KPI strip and Unit Economics now run on <b>${pending.name}</b>.</div>`;
              applyBtn.disabled = true;
              FinOps.go("overview");
            }
          });

          document.getElementById("restoreBtn").addEventListener("click", () => {
            restoreOriginal();
            pending = null; applyBtn.disabled = true;
            report.innerHTML = `<div class="note">Restored the original generated dataset.</div>`;
            FinOps.go("overview");
          });

          document.getElementById("sampleBtn").addEventListener("click", () => {
            const res = applyCSV(sampleCSV(), "sample-billing.csv (built-in)", true);
            report.innerHTML = res.ok
              ? `<div class="note good"><b>✓ Sample loaded</b> — ${res.report.rows.toLocaleString()} generated rows through the same validation + analysis pipeline. Click Apply-style views above to explore it.</div>`
              : `<div class="note warn">Sample failed: ${res.report.errors.join(" ")}</div>`;
            FinOps.go("overview");
          });
        },
      },
    },
  });
})();
