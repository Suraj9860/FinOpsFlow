/* SAMPLE FIXTURE — replace with the analytics team's real export.
   Contract (must keep these keys exactly):
     sample, period, mrrNet, mrrGrowth, churnAvg,
     byUnit[{name, mrr, churn, nps}]
   Unit names MUST match the BusinessUnit values in FinOpsFlow_Billing.csv
   so the cross-module join works. "sample" stays true until the real data
   lands. */
window.ANALYTICS_DATA = {
  sample: true,
  period: "2025-01 .. 2025-12",
  mrrNet: 1792000,
  mrrGrowth: 18.4,
  churnAvg: 4.2,
  byUnit: [
    { name: "Engineering",     mrr: 430000, churn: 3.1, nps: 42 },
    { name: "Analytics",      mrr: 390000, churn: 4.6, nps: 38 },
    { name: "Shared Services",mrr: 310000, churn: 5.8, nps: 29 },
    { name: "Operations",     mrr: 350000, churn: 4.4, nps: 35 },
    { name: "Product",        mrr: 210000, churn: 4.9, nps: 31 },
  ],
};
