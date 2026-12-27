"""Preview-aligned executive summary: billed amounts and explicit scenario inputs."""
from datetime import timedelta
from decimal import Decimal
import pandas as pd
from common.period_metrics import previous_window, growth_percent
from common.optimization_planner import full_months,load_portfolio,plan,CoverageError
from common.anomaly_detection import detect,HISTORY_DAYS,METHODS
from common.budget_forecast import complete_months,latest_consecutive,forecast

def daily_scope(ctx,query,start=None,end=None):
    where,params,rev,_=ctx
    start=start or params[1]; end=end or params[2]
    return query('SELECT ChargePeriodStart AS day, ProviderName AS provider, SUM(EffectiveCost) AS cost FROM billing'+where+' GROUP BY 1,2 ORDER BY 1',
                 (params[0],start,end,*params[3:]),rev)

def has_coverage(df,providers,start,end):
    n=(end-start).days+1
    if df.empty: return False
    return all(df.loc[df.provider.eq(p),'day'].nunique()==n for p in providers)

def calculate(ctx,query,rate=10,period_budget=0):
    _,params,rev,currency=ctx
    start,end=params[1:3]; providers=params[3:]
    current=daily_scope(ctx,query)
    total=float(current.cost.sum())
    observed=has_coverage(current,providers,start,end)
    prev_start,prev_end=previous_window(start,end)
    prior=daily_scope(ctx,query,prev_start,prev_end)
    delta=growth_percent(total,prior.cost.sum()) if observed and has_coverage(prior,providers,prev_start,prev_end) else None
    savings=None; scenario_month=None; scenario_rows=[]
    for month in reversed(full_months(start,end)):
        try: groups=load_portfolio(ctx,month,'EffectiveCost',query)
        except CoverageError: continue
        ranked=sorted((k for k,v in groups.items() if v>0),key=lambda k:(-groups[k],str(k)))
        if not ranked: continue
        scenario_rows,summary=plan(groups,dict.fromkeys(ranked[:5],rate))
        savings=Decimal(summary['monthly_reduction_cents'])/100;scenario_month=month
        break
    hist=daily_scope(ctx,query,start-timedelta(days=HISTORY_DAYS),end)
    daily=hist.groupby('day',as_index=False).cost.sum()
    if daily.empty: flagged=None; coverage=0
    else:
        scored=detect(daily,method=METHODS[0])
        sel=scored[scored.day.between(pd.Timestamp(start),pd.Timestamp(end))]
        coverage=int(sel.evaluated.sum());flagged=int(sel.flag.sum()) if coverage else None
    utilization=total/period_budget*100 if period_budget>0 and observed else None
    # Forecast uses only dates containing every selected provider, no zero fill.
    good=current.groupby('day').filter(lambda x:x.provider.nunique()==len(providers))
    daily_good=good.groupby('day',as_index=False).cost.sum()
    complete=latest_consecutive(complete_months([(pd.Timestamp(d).date(),c) for d,c in daily_good.itertuples(index=False,name=None)],start,end))
    projection=forecast(complete,horizon=3,method='average') if len(complete)>=3 else []
    return dict(total=total,delta=delta,savings=savings,scenario_month=scenario_month,scenario_rows=scenario_rows,
                coverage=coverage,flagged=flagged,utilization=utilization,complete=observed,projection=projection)
