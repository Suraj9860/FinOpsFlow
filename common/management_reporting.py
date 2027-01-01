"""Session-local, exact-scope management reports and printable HTML.

Only previously rendered dashboard output is used. No network, raw billing
export, cross-session cache or inference of realized savings.
"""
from dataclasses import dataclass
from datetime import datetime, timezone
from html import escape
import json
from common.business_insights import PAGES

SNAPSHOT_KEY="finops053_management_reports"


@dataclass(frozen=True)
class ReportScope:
    revision: str
    source: str
    start: str
    end: str
    currency: str
    providers: tuple

    @classmethod
    def from_params(cls, params, revision, source):
        if len(params)<4 or params[1]>params[2]:
            raise ValueError("Report requires a complete billing selection")
        return cls(str(revision),str(source),str(params[1]),str(params[2]),
                   str(params[0]),tuple(sorted(set(map(str,params[3:])))))


@dataclass(frozen=True)
class ReportKpi:
    label: str
    value: str
    note: str
    comparison: str = ""
    detail: str = ""


def kpi_snapshot(items, comparisons=None):
    comparisons=[None]*len(items) if comparisons is None else comparisons
    if len(items)!=len(comparisons):
        raise ValueError("One comparison entry per KPI")
    return tuple(ReportKpi(str(label),str(value),str(note),
                           str(c.text) if c is not None else "",
                           str(c.detail) if c is not None else "")
                 for (label,value,note),c in zip(items,comparisons))


@dataclass(frozen=True)
class ReportTable:
    title: str
    columns: tuple
    rows: tuple
    note: str = ""


def report_table(title, records, limit=50, note=""):
    """Bound each printed table; the dashboard's original CSV is the full detail."""
    if not records:
        return ReportTable(title,(),(),"No records in the selected analysis." + (" "+note if note else ""))
    cols=tuple(records[0])
    clipped=records[:limit]
    if len(records)>limit:
        note=(note+" " if note else "")+f"Showing {limit:,} of {len(records):,} rows; use the dashboard CSV for full detail."
    return ReportTable(title,cols,tuple(tuple(str(r.get(c,"")) for c in cols) for r in clipped),note)


@dataclass(frozen=True)
class Snapshot:
    page: str
    scope: ReportScope
    basis: str
    full_scope: bool
    scope_reason: str
    assumptions: str
    generated_at: str
    rows: tuple
    kpis: tuple
    tables: tuple


def make_snapshot(page, params, revision, source, basis, scope, rows, kpis=(), tables=(),
                  full_scope=True, scope_reason=""):
    if page not in PAGES or not rows or any(r.get("dashboard")!=page for r in rows):
        raise ValueError("Invalid dashboard snapshot")
    report_scope=ReportScope.from_params(params,revision,source)
    # Validate every row against this snapshot; exact provider identity is kept
    # separately (a comma inside a provider name cannot alias a different set).
    for r in rows:
        if (r.get("warehouse_revision")!=report_scope.revision or
            r.get("period_start")!=report_scope.start or r.get("period_end")!=report_scope.end or
            r.get("currency")!=report_scope.currency or r.get("cost_basis")!=basis or
            r.get("providers")!=", ".join(map(str,params[3:])) or
            r.get("provenance")!=report_scope.source+"; interpretation and modeled assumptions only"):
            raise ValueError("Snapshot metadata differs from rendered report")
    return Snapshot(page,report_scope,str(basis),bool(full_scope),str(scope_reason),
                    json.dumps(scope,default=str,ensure_ascii=False,sort_keys=True),
                    str(rows[0]["generated_at_utc"]),tuple(dict(r) for r in rows),
                    tuple(kpis),tuple(tables))


def invalidate_page(state,page):
    """A rerun must succeed before its prior output can be considered current."""
    snapshots=dict(state.get(SNAPSHOT_KEY,{}))
    snapshots.pop(page,None)
    state[SNAPSHOT_KEY]=snapshots


def matching_snapshots(snapshots, current):
    """Only exact global billing scope, with no page-specific narrowing."""
    matches=[]
    status={}
    for page in PAGES:
        item=snapshots.get(page)
        if not isinstance(item,Snapshot) or item.page!=page:
            status[page]="Not generated — visit dashboard"
        elif item.scope!=current:
            status[page]="Different billing scope — revisit"
        elif not item.full_scope:
            status[page]="Narrowed analysis — clear local scope and revisit"
        else:
            matches.append(item); status[page]="Ready"
    return tuple(matches),status


def _e(value):
    return escape(str(value),quote=True)


def _assumption(value):
    if isinstance(value,dict):
        return "; ".join(f"{k}: {_assumption(v)}" for k,v in value.items()) or "None"
    if isinstance(value,(tuple,list)):
        return "; ".join(_assumption(v) for v in value) or "None"
    if value is None:
        return "None"
    if isinstance(value,bool):
        return "Yes" if value else "No"
    return str(value)


STYLE = """
*{box-sizing:border-box}html{color:#14223a;background:#eaf0f6;font-family:Arial,Helvetica,sans-serif;line-height:1.48}
body{max-width:1040px;margin:30px auto;padding:0 20px}
main{background:#fff;border:1px solid #d4deeb;padding:35px 40px;border-radius:16px}
header{border-bottom:3px solid #1a9caa;padding-bottom:18px;margin-bottom:20px}
.brand{font-weight:800;letter-spacing:-1px;font-size:25px;color:#102741}.brand span{color:#0a81b8}
h1{font-size:31px;line-height:1.14;margin:12px 0 6px;color:#102741}
h2{font-size:23px;color:#102741;margin:24px 0 10px;border-bottom:2px solid #d8e5ee;padding-bottom:7px}
h3{font-size:16px;margin:14px 0 7px;color:#12677e}
p{margin:5px 0 9px}.muted{color:#52677d;font-size:12px}.scope{display:grid;grid-template-columns:1fr 1fr;gap:8px 22px;margin:14px 0}
.scope div{border-left:3px solid #0a81b8;padding-left:10px;overflow-wrap:anywhere}.scope b{display:block;font-size:11px;text-transform:uppercase;letter-spacing:.05em;color:#52677d}
.notice{background:#edf6f7;border-left:4px solid #1a9caa;border-radius:4px;padding:10px 13px;margin:14px 0;font-size:12px}
.notice.partial{background:#fff3e3;border-color:#b57515;color:#694714}
.kpis{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:10px;margin:12px 0 16px}
.kpi{border:1px solid #d7e3ed;border-top:3px solid #0a81b8;background:#f4f9fc;padding:11px 13px;border-radius:8px;break-inside:avoid;overflow-wrap:anywhere}
.kpi:nth-child(2){border-top-color:#14967e}.kpi:nth-child(3){border-top-color:#7559bd}.kpi:nth-child(4){border-top-color:#c48827}
.kpi-label{font-size:12px;color:#52677d}.kpi-value{font-weight:800;font-size:21px;line-height:1.2;margin:3px 0 5px;color:#102741}.comparison{color:#12677e;font-weight:700;font-size:12px}
.finding{border-left:3px solid #a6cbd7;padding:4px 12px;margin:10px 0 14px;break-inside:avoid;overflow-wrap:anywhere}
.finding h3{margin:0 0 5px}.finding p{font-size:13px}
dl{display:grid;grid-template-columns:minmax(110px,31%) 1fr;gap:4px 12px;margin:8px 0 12px;font-size:12px;overflow-wrap:anywhere}
dt{font-weight:bold;color:#42546b}dd{margin:0;white-space:pre-wrap;overflow-wrap:anywhere}
table{width:100%;border-collapse:collapse;margin:8px 0 12px;font-size:12px;table-layout:auto;overflow-wrap:anywhere}
th{background:#e7f0f5;color:#244052;text-align:left;font-size:11px}
th,td{border-bottom:1px solid #dce5ed;padding:7px 8px;vertical-align:top}tr{break-inside:avoid}
footer{border-top:1px solid #dce5ed;margin-top:26px;padding-top:12px;color:#52677d;font-size:11px}
@media(max-width:620px){body{padding:0 8px;margin:8px auto}main{padding:20px 16px}.scope,.kpis{grid-template-columns:1fr}h1{font-size:25px}}
@page{size:A4;margin:12mm 15mm}
@media print{html,body{background:white}body{max-width:none;margin:0;padding:0}main{border:0;padding:0;border-radius:0}h1{font-size:26px}h2{font-size:20px}h2,h3{break-after:avoid}.dashboard>h2+ p{break-after:avoid}.kpis{break-inside:avoid}thead{display:table-header-group}*{-webkit-print-color-adjust:exact;print-color-adjust:exact}.kpi-value{font-size:19px}footer{margin-top:12px;padding-top:6px}.finding{margin:8px 0 10px}.kpis{margin:8px 0 12px}}
"""


def html_report(snapshots, current, consolidated=False, statuses=None, now=None):
    """Offline, escaped HTML, printable using the browser's native Print/PDF."""
    items=tuple(snapshots)
    if not items:
        raise ValueError("Nothing to export")
    if consolidated:
        if len({s.page for s in items})!=len(items) or any(s.scope!=current or not s.full_scope for s in items):
            raise ValueError("Cannot consolidate incompatible billing scopes")
        items=tuple(sorted(items,key=lambda s:PAGES.index(s.page)))
    elif len(items)!=1 or items[0].scope!=current:
        raise ValueError("Single dashboard report requires its own exact scope")
    title="Consolidated management report" if consolidated else items[0].page+" management report"
    stamp=now or datetime.now(timezone.utc).isoformat(timespec="seconds")
    scope=[("Billing period",current.start+" to "+current.end),("Currency",current.currency),
           ("Providers",", ".join(current.providers)),("Billing source",current.source),
           ("Dataset revision",current.revision),("Exported (UTC)",stamp)]
    meta="".join(f"<div><b>{_e(k)}</b>{_e(v)}</div>" for k,v in scope)
    disclaimer=("Financial values reflect the selected billing data (signed net costs include credits). "
                "Scenario estimates, anomaly flags and recommendations are not verified savings, actual profit, or confirmed billing errors.")
    status_html=""
    if consolidated:
        selected={s.page for s in items}
        missing=[p for p in PAGES if p not in selected]
        if missing:
            listing="".join(f"<li>{_e(p)}: {_e((statuses or {}).get(p,'Not included'))}</li>" for p in missing)
            status_html=f'<div class="notice partial"><b>Partial report · {len(items)}/6 dashboards.</b> Excluded dashboards:<ul>{listing}</ul></div>'
        else:
            status_html='<div class="notice"><b>Complete report · 6/6 dashboards.</b> All sections match the same billing scope.</div>'
        status_html+='<p class="muted">Sections use their own stated analytical settings and cost bases. Do not add costs across dashboards; these are overlapping views of the same selection.</p>'
    sections=[]
    for s in items:
        scope_note="" if s.full_scope else f'<div class="notice partial">Narrowed page analysis: {_e(s.scope_reason)}. This snapshot is excluded from a portfolio-level consolidated report.</div>'
        cards=[]
        for card in s.kpis:
            change=(f'<div class="comparison">{_e(card.comparison)}</div><div class="muted">{_e(card.detail)}</div>' if card.comparison else "")
            cards.append(f'<div class="kpi"><div class="kpi-label">{_e(card.label)}</div><div class="kpi-value">{_e(card.value)}</div><div class="muted">{_e(card.note)}</div>{change}</div>')
        assumptions=json.loads(s.assumptions)
        assumption_html="".join(f"<dt>{_e(k)}</dt><dd>{_e(_assumption(v))}</dd>" for k,v in assumptions.items())
        findings="".join(f'<div class="finding"><h3>{_e(r["finding"])}</h3><p>{_e(r["business_insight"])}</p><p><b>Recommended action:</b> {_e(r["recommended_action"])}</p><p><b>Business impact:</b> {_e(r["business_impact"])}</p></div>' for r in s.rows)
        tables=[]
        for t in s.tables:
            head="".join(f"<th scope='col'>{_e(c)}</th>" for c in t.columns)
            body="".join("<tr>"+"".join(f"<td>{_e(c)}</td>" for c in row)+"</tr>" for row in t.rows)
            tables.append(f"<h3>{_e(t.title)}</h3>"+(f"<table><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table>" if t.columns else "")+(f'<p class="muted">{_e(t.note)}</p>' if t.note else ""))
        sections.append(f'<section class="dashboard"><h2>{_e(s.page)}</h2><p class="muted">Cost basis: {_e(s.basis)} · Snapshot generated (UTC): {_e(s.generated_at)}</p>{scope_note}<div class="kpis">{"".join(cards)}</div><h3>Scope & assumptions</h3><dl>{assumption_html}</dl>{"".join(tables)}<h3>Business insights & recommended actions</h3>{findings}</section>')
    return ('<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
            '<meta http-equiv="Content-Security-Policy" content="default-src \'none\'; style-src \'unsafe-inline\'; base-uri \'none\'; form-action \'none\'">'
            f'<title>{_e(title)} | FinOpsFlow</title><style>{STYLE}</style></head><body><main><header><div class="brand">FinOps<span>Flow</span></div><h1>{_e(title)}</h1>'
            f'<p class="muted">Cloud Financial Intelligence · v0.5.4</p></header><div class="scope">{meta}</div>{status_html}<div class="notice">{_e(disclaimer)}</div>'
            f'{"".join(sections)}<footer>FinOpsFlow · Designed & developed by Suraj Molawade. Open this file in a browser and choose Print / Save as PDF.</footer></main></body></html>').encode("utf-8")


def render_report_controls(container,snapshot,state):
    import streamlit as st
    import pandas as pd
    from common.business_insights import csv_report
    snapshots=dict(state.get(SNAPSHOT_KEY,{}))
    snapshots[snapshot.page]=snapshot
    state[SNAPSHOT_KEY]=snapshots
    matched,status=matching_snapshots(snapshots,snapshot.scope)
    slug=snapshot.page.lower().replace(" ","_")
    with container.expander("Management reports & exports",expanded=False):
        st.caption("Export the displayed KPIs, scope, findings and recommendations. Open the HTML in a browser and use Ctrl+P → Save as PDF.")
        a,b=st.columns(2)
        a.download_button("Download dashboard report (HTML)",html_report((snapshot,),snapshot.scope),
                          f"finopsflow_{slug}_report.html","text/html",key="report053_html_"+slug,on_click="ignore")
        b.download_button("Export dashboard insights (CSV)",csv_report(snapshot.rows),
                          f"finopsflow_insights_{slug}.csv","text/csv",key="report053_csv_"+slug,on_click="ignore")
        st.subheader(f"Consolidated report · {len(matched)}/6 ready")
        if len(matched)==6:
            st.success("All six dashboards match the current billing scope.")
        else:
            st.caption("Partial report: only matching, full-scope snapshots are included. Visit the remaining dashboards with the same global filters; clear local drill-downs for the portfolio report.")
        st.dataframe(pd.DataFrame([{"Dashboard":p,"Status":s} for p,s in status.items()]),
                     hide_index=True,width="stretch")
        if matched:
            rows=[r for s in matched for r in s.rows]
            a,b=st.columns(2)
            a.download_button(f"Download matching report ({len(matched)}/6)",html_report(matched,snapshot.scope,True,status),
                              "finopsflow_consolidated_report.html","text/html",key="report053_combined_html_"+slug,on_click="ignore")
            b.download_button("Export matching insights (CSV)",csv_report(rows),
                              "finopsflow_matching_dashboard_insights.csv","text/csv",key="report053_combined_csv_"+slug,on_click="ignore")
        else:
            st.info("No full-scope dashboard snapshots are available yet.")
        st.caption("Reports use each dashboard's most recent successful render in this session. Cost bases and analytical assumptions can differ and remain labeled. Reports are not recalculated in the background.")
