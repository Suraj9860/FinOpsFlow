/* SAMPLE FIXTURE — replace with the CRM team's real export.
   Contract (must keep these keys exactly):
     period, totals{dealsClosed,pipelineValue,valueClosed},
     monthly{labels[12], value[12]}, byUnit[{name,deals/avgDealValue}]
   Unit names MUST match the BusinessUnit values in FinOpsFlow_Billing.csv
   (Engineering, Analytics, Shared Services, Operations, Product) so the
   Economics join works. "sample" stays true until the real data lands. */
window.DEALS_DATA = {
  sample: true,
  period: "2025-01 .. 2025-12",
  totals: { dealsClosed: 360, pipelineValue: 22400000, valueClosed: 14530000 },
  monthly: {
    labels: ["01","02","03","04","05","06","07","08","09","10","11","12"],
    value:  [800000, 820000, 900000, 950000, 1020000, 1080000,
             1180000, 1220000, 1300000, 1420000, 1560000, 1850000],
  },
  byUnit: [
    { name: "Engineering",       deals: 8, avgDealValue: 42000 },
    { name: "Analytics",        deals: 7, avgDealValue: 38000 },
    { name: "Shared Services",  deals: 6, avgDealValue: 45000 },
    { name: "Operations",       deals: 6, avgDealValue: 40000 },
    { name: "Product",          deals: 3, avgDealValue: 33000 },
  ],
};
