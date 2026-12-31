"""Observed billing coverage and signed unassigned costs, before local drill-down."""
from dataclasses import dataclass
from datetime import date
from decimal import Decimal

# Same missing-owner vocabulary as common.cost_allocation.classify.
MISSING_OWNER = ("", "unknown", "unassigned", "unallocated", "n/a", "null", "none")


def _date(value):
    return value if type(value) is date else (value.date() if hasattr(value, "date") else date.fromisoformat(str(value)))


def missing_intervals(observed, start, end):
    """Compress gaps into inclusive date intervals without enumerating the calendar."""
    if start > end:
        raise ValueError("Invalid billing range")
    lo, hi = start.toordinal(), end.toordinal()
    cursor = lo
    result = []
    for ordinal in sorted({_date(d).toordinal() for d in observed if start <= _date(d) <= end}):
        if ordinal > cursor:
            result.append((date.fromordinal(cursor), date.fromordinal(ordinal-1)))
        cursor = ordinal+1
    if cursor <= hi:
        result.append((date.fromordinal(cursor),end))
    return tuple(result)


@dataclass(frozen=True)
class ProviderQuality:
    provider: str
    charge_rows: int
    observed_days: int
    missing_days: int
    unassigned_rows: int
    net_effective: Decimal
    net_unassigned: Decimal
    gaps: tuple


@dataclass(frozen=True)
class QualitySummary:
    start: date
    end: date
    currency: str
    observed_days: int
    provider_rows: tuple
    gaps: tuple

    @property
    def days(self): return (self.end-self.start).days+1
    @property
    def missing_days(self): return self.days-self.observed_days
    @property
    def missing_provider_days(self): return sum(p.missing_days for p in self.provider_rows)
    @property
    def charge_rows(self): return sum(p.charge_rows for p in self.provider_rows)
    @property
    def unassigned_rows(self): return sum(p.unassigned_rows for p in self.provider_rows)
    @property
    def net_effective(self): return sum((p.net_effective for p in self.provider_rows),Decimal(0))
    @property
    def net_unassigned(self): return sum((p.net_unassigned for p in self.provider_rows),Decimal(0))


def analyze_quality(ctx, query):
    """One grouped SQL query; preserve cent-precision decimal values as text.

    Missing days indicate absent rows, not confirmed ingestion errors or zero cost.
    """
    where,params,revision,currency=ctx
    start,end=params[1:3]
    selected=tuple(dict.fromkeys(map(str,params[3:])))
    if not selected or start>end:
        raise ValueError("Expected a complete global billing scope")
    expected=(end-start).days+1
    owner="lower(regexp_replace(coalesce(BusinessUnit,''), '^\\s+|\\s+$', '', 'g'))"
    names=",".join("'"+s+"'" for s in MISSING_OWNER)
    unknown=f"{owner} IN ({names})"
    sql=(f"SELECT ProviderName AS provider, ChargePeriodStart AS day, COUNT(*) AS charge_rows, "
         f"CAST(SUM(EffectiveCost) AS VARCHAR) AS net_effective, "
         f"SUM(CASE WHEN {unknown} THEN 1 ELSE 0 END) AS unassigned_rows, "
         f"CAST(SUM(CASE WHEN {unknown} THEN EffectiveCost ELSE 0 END) AS VARCHAR) AS net_unassigned "
         f"FROM billing{where} GROUP BY 1,2 ORDER BY 1,2")
    daily=query(sql,params,revision)
    grouped={p:{"days":set(),"rows":0,"unassigned":0,"cost":Decimal(0),"unknown":Decimal(0)} for p in selected}
    all_days=set()
    for row in daily.itertuples(index=False):
        provider=str(row.provider)
        day=_date(row.day)
        if provider not in grouped or not start<=day<=end:
            raise ValueError("Quality query returned data outside the selected scope")
        g=grouped[provider]
        g["days"].add(day); all_days.add(day)
        g["rows"]+=int(row.charge_rows);g["unassigned"]+=int(row.unassigned_rows)
        g["cost"]+=Decimal(str(row.net_effective));g["unknown"]+=Decimal(str(row.net_unassigned))
    rows=[]
    for provider,g in grouped.items():
        rows.append(ProviderQuality(provider,g["rows"],len(g["days"]),expected-len(g["days"]),
            g["unassigned"],g["cost"],g["unknown"],missing_intervals(g["days"],start,end)))
    return QualitySummary(start,end,currency,len(all_days),tuple(rows),missing_intervals(all_days,start,end))


def money(amount,currency):
    return f"{currency} {amount:,.2f}"


def provider_table(q):
    return [
        {"Provider":p.provider,"Observed days":p.observed_days,"Missing days":p.missing_days,
         "Observed coverage":f"{p.observed_days/q.days:.1%}","Charge rows":p.charge_rows,
         "Unassigned rows":p.unassigned_rows,"Net unassigned cost":money(p.net_unassigned,q.currency)}
        for p in q.provider_rows]


def gap_table(q):
    def record(kind,provider,lo,hi):
        return {"Scope":kind,"Provider":provider,"Missing from":str(lo),"Missing through":str(hi),
                "Calendar days":(hi-lo).days+1}
    result=[record("No selected provider reports", "All selected",lo,hi) for lo,hi in q.gaps]
    for p in q.provider_rows:
        result.extend(record("Provider missing",p.provider,lo,hi) for lo,hi in p.gaps)
    return result


QUALITY_NOTE=("Coverage means at least one billing row on a calendar day, not proof that an export is complete. "
              "Missing days are not zero cost or confirmed billing errors. Unassigned rows use the same missing-owner "
              "labels as Cost Allocation. Net unassigned effective cost includes credits which may offset charges. "
              "Shared Services is a known pool, not an unassigned owner.")


def render_quality(q, container):
    import pandas as pd
    from common.export_safety import safe_csv
    coverage=provider_table(q)
    gaps=gap_table(q)
    with container.expander("Data quality & observed billing coverage",expanded=False):
        import streamlit as st
        st.caption(f"{q.start} to {q.end} · {q.currency} · global billing scope, before resource drill-down")
        slots=st.columns(4)
        slots[0].metric("Billing days observed",f"{q.observed_days}/{q.days}",help="Any selected provider.")
        slots[1].metric("Missing provider-days",f"{q.missing_provider_days:,}",help="Sum across selected providers.")
        slots[2].metric("Unassigned charge rows",f"{q.unassigned_rows:,}",help=f"Out of {q.charge_rows:,} rows.")
        slots[3].metric("Net unassigned cost",money(q.net_unassigned,q.currency),help="Signed effective cost; includes credits.")
        if q.missing_days:
            st.warning(f"{q.missing_days:,} calendar day(s) have no records from any selected provider.")
        if q.unassigned_rows:
            st.info("Review the owner labels on unassigned charge rows; credits can offset positive costs.")
        st.dataframe(pd.DataFrame(coverage[:250]),hide_index=True,width="stretch")
        if len(coverage)>250: st.caption(f"Showing the first 250 of {len(coverage):,} providers. The CSV contains all providers.")
        if gaps:
            st.subheader("Missing date intervals")
            st.dataframe(pd.DataFrame(gaps[:100]),hide_index=True,width="stretch")
            if len(gaps)>100: st.caption(f"Showing the first 100 of {len(gaps):,} intervals. The CSV contains all intervals.")
            st.download_button("Export all missing intervals",safe_csv(pd.DataFrame(gaps)),"finopsflow_billing_gaps.csv","text/csv",key="quality053_gaps")
        else:
            st.success("Every selected provider has at least one observed charge row on each selected day.")
        st.download_button("Export provider coverage",safe_csv(pd.DataFrame(coverage)),"finopsflow_provider_coverage.csv","text/csv",key="quality053_coverage")
        st.caption(QUALITY_NOTE)
    return coverage,gaps
