"""Generate independent, scope-aware review actions from existing analytics."""
import hashlib
import json
from datetime import datetime, timezone

STATUSES = ('Open', 'In progress', 'Resolved', 'Dismissed')

def action_rows(reports):
    rows = []
    for report in reports:
        identity = [report[k] for k in ('dashboard','finding','period_start','period_end','currency','providers','cost_basis','scope_and_assumptions','warehouse_revision','business_insight')]
        key = hashlib.sha256(json.dumps(identity).encode()).hexdigest()
        high = {'Largest flagged daily deviation'}
        low = {'No flagged days','Scenario not available','Trend comparison unavailable'}
        priority = 'High' if report['finding'] in high else 'Low' if report['finding'] in low else 'Medium'
        rows.append(dict(report, action_id=key, priority=priority))
    return rows

def update_action(state, key, status, owner, note):
    if status not in STATUSES:
        raise ValueError('Invalid status')
    old = state.get(key, {})
    event = dict(status=status, owner=owner.strip(), note=note.strip(), at=datetime.now(timezone.utc).isoformat())
    return {**state, key: {**event, 'history': [*old.get('history', []), event]}}

def generate(ctx):
    import pandas as pd
    from common.sql_analytics import query, aggregate, provenance, selected_import
    from common.business_insights import (make_report, executive_insights, cloud_insights, unit_insights, allocation_insights, anomaly_insights, optimization_insights)
    from common.unit_economics import daily_economics, totals, monthly_changes
    from common.cost_allocation import allocate_months, summarize
    from common.anomaly_detection import detect, HISTORY_DAYS, METHODS
    where, params, rev, currency = ctx
    params = (*params[:3], *sorted(params[3:]))
    def q(sql, p=params): return query(sql + where, p, rev)
    k = q('SELECT count(*) AS records, sum(BilledCost) AS billed, sum(EffectiveCost) AS effective FROM billing').iloc[0]
    if not k.records: return [], {}
    reports, errors = [], {}
    def add(page, scope, fn, basis='Effective cost'):
        try: reports.extend(make_report(page, params, rev, basis, scope, fn(),provenance=provenance()))
        except Exception as exc: errors[page] = str(exc)
    add('Executive Overview', {}, lambda: executive_insights(k, aggregate('ProviderName',ctx), aggregate('ServiceName',ctx), aggregate("date_trunc('month', ChargePeriodStart)",ctx), currency), 'Effective and billed cost')
    def grouped(sql): return query(sql, params, rev)
    add('Cloud Cost Analysis', {'Drill-down':'All'}, lambda: cloud_insights(grouped('SELECT ProviderName AS provider, ServiceName AS service, ResourceId AS resource, sum(EffectiveCost) AS effective FROM billing'+where+' GROUP BY 1,2,3'), 'effective',currency))
    days=(params[2]-params[1]).days+1
    def units():
        daily=daily_economics(grouped('SELECT ChargePeriodStart AS day, sum(EffectiveCost) AS cost FROM billing'+where+' GROUP BY 1 ORDER BY 1'))
        all_providers=query('SELECT DISTINCT ProviderName FROM billing WHERE BillingCurrency=?',(currency,),rev).iloc[:,0]
        full=set(params[3:])==set(all_providers)
        return unit_insights(totals(daily),monthly_changes(daily),currency,days,full,False)
    if selected_import() is None:
        add('Unit Economics', {'Telemetry':'Simulated','Premium intensity':2,'Revenue':'Disabled'},units)
    else:
        errors['Unit Economics']='Requires operational telemetry; switch to Demo to use the simulated 2025 model.'
    def allocation():
        detail,audit=allocate_months(grouped("SELECT date_trunc('month', ChargePeriodStart) AS period, BusinessUnit AS unit, CAST(sum(EffectiveCost)*100 AS BIGINT) AS cost_cents FROM billing"+where+' GROUP BY 1,2'))
        return allocation_insights(summarize(detail),audit,currency,'Direct cost weighted')
    add('Cost Allocation', {'Method':'Direct cost weighted'},allocation)
    def anomalies():
        history=(pd.Timestamp(params[1])-pd.Timedelta(days=HISTORY_DAYS)).date()
        daily=query('SELECT ChargePeriodStart AS day, sum(EffectiveCost) AS cost FROM billing'+where+' GROUP BY 1 ORDER BY 1',(currency,history,*params[2:]),rev)
        scored=detect(daily,method=METHODS[0]); d=scored.loc[scored.day.between(pd.Timestamp(params[1]),pd.Timestamp(params[2]))]
        return anomaly_insights(d,d[d.flag],days,currency,METHODS[0])
    add('Anomaly Detection', {'Method':'Robust baseline','Threshold':3.5,'Direction':'Increases only'},anomalies)
    add('Cost Optimization', {'Scenario':'Not calculated'},lambda: optimization_insights(grouped('SELECT ProviderName AS provider, ServiceName AS service, sum(EffectiveCost) AS cost FROM billing'+where+' GROUP BY 1,2'),None,currency))
    return action_rows(reports),errors
