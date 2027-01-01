"""Bounded, scope-aware cost exploration and provider comparisons.

Values are signed net observations, not estimates of missing billing or savings.
SQL identifiers are selected from fixed allowlists; category and provider values
are always bound parameters.
"""
from calendar import monthrange
from datetime import date, timedelta
from hashlib import sha256
import pandas as pd
import plotly.graph_objects as go
from common.presentation import COLORS, SERIES

DIMENSIONS = {
    "Providers":"ProviderName", "Services":"ServiceName", "Regions":"RegionName",
    "Departments":"BusinessUnit", "Resources":"ResourceId", "Charge categories":"ChargeCategory",
}
MEASURES = {"effective":"EffectiveCost", "billed":"BilledCost"}
ORDERS = ("Highest net cost", "Largest absolute net cost", "Lowest net cost")
PROVIDER_LIMIT = 8


def scope_key(ctx, *parts):
    """Widget identity follows the actual scope and active analytical settings."""
    return sha256(repr((ctx[0], tuple(ctx[1]), str(ctx[2]), ctx[3], parts)).encode()).hexdigest()[:24]


def rank_categories(data, measure, order, limit):
    if measure not in MEASURES or order not in ORDERS or limit<1:
        raise ValueError("Invalid explorer ranking")
    frame=data.copy()
    frame["_rank"]=frame[measure].abs() if order==ORDERS[1] else frame[measure]
    # Stable alphabetical tiebreak independent of query row ordering.
    frame=frame.sort_values(["_rank","category"],ascending=[order==ORDERS[2],True],
                            kind="stable").drop(columns="_rank")
    return frame,frame.head(limit)


def category_details(ctx, query, dimension, categories):
    if dimension not in DIMENSIONS.values():
        raise ValueError("Unsupported explorer dimension")
    where,params,rev,_=ctx
    categories=tuple(dict.fromkeys(categories))
    if not categories:
        raise ValueError("Select at least one category")
    detail="RegionName" if dimension=="ServiceName" else "ServiceName"
    marks=",".join("?" for _ in categories)
    sql=(f"SELECT ProviderName AS provider, {detail} AS detail, "
         "sum(BilledCost) AS billed, sum(EffectiveCost) AS effective, count(*) AS records "
         "FROM billing"+where+f" AND {dimension} IN ({marks}) GROUP BY 1,2")
    return query(sql,(*params,*categories),rev),detail


def chart_categories(event, allowed):
    """Reject stale/unrecognized chart selections. Use labels, not point indices."""
    if not event:
        return ()
    try:
        points=event["selection"]["points"]
    except (KeyError, TypeError):
        return ()
    valid=set(allowed)
    chosen=[]
    for point in points:
        if not isinstance(point,dict):
            continue
        value=point.get("customdata")
        if isinstance(value,(tuple,list)):
            value=value[0] if len(value) else None
        if isinstance(value,str) and value in valid and value not in chosen:
            chosen.append(value)
    return tuple(chosen)


def rank_figure(top, measure, currency, dimension):
    values=top[measure].tolist()
    labels=top.category.astype(str).tolist()
    colors=[("#e98c73" if v<0 else COLORS.get(name,"#29b6f1")) for name,v in zip(labels,values)]
    fig=go.Figure(go.Bar(x=values,y=labels,orientation="h",marker_color=colors,
        customdata=[[name,int(records)] for name,records in zip(labels,top.records)],
        selected=dict(marker=dict(opacity=1)),unselected=dict(marker=dict(opacity=.36)),
        hovertemplate="%{y}<br>"+currency+" %{x:,.2f}<br>%{customdata[1]:,} charge rows<extra></extra>"))
    return fig.update_layout(title=f"{dimension} · {measure} cost",clickmode="event+select",
                             showlegend=False,dragmode=False).update_yaxes(autorange="reversed").update_xaxes(
                                 tickprefix=currency+" ",tickformat="~s",zeroline=True)


def bucket_windows(start, end):
    """Expected observation days in each selected daily/monthly/yearly bucket."""
    start,end = pd.Timestamp(start).date(),pd.Timestamp(end).date()
    if end<start:
        raise ValueError("Invalid date range")
    months=(end.year-start.year)*12+end.month-start.month+1
    grain="day" if (end-start).days+1<=62 else "month" if months<=120 else "year"
    result=[]
    cursor=start if grain=="day" else start.replace(day=1) if grain=="month" else start.replace(month=1,day=1)
    while cursor<=end:
        if grain=="day":
            last=cursor
        elif grain=="month":
            last=cursor.replace(day=monthrange(cursor.year,cursor.month)[1])
        else:
            last=cursor.replace(month=12,day=31)
        expected=(min(last,end)-max(cursor,start)).days+1
        result.append((cursor,expected))
        if last>=end:
            break
        cursor=last+timedelta(days=1)
    if len(result)>120:
        raise ValueError("For provider trends, select a period of at most 120 calendar years.")
    return grain,tuple(result)


def provider_observations(ctx, query, compared):
    where,params,rev,_=ctx
    compared=tuple(dict.fromkeys(compared))
    if not compared or len(compared)>PROVIDER_LIMIT or not set(compared).issubset(params[3:]):
        raise ValueError("Choose 1–8 providers in the global billing selection")
    grain,windows=bucket_windows(*params[1:3])
    marks=",".join("?" for _ in compared)
    bucket="ChargePeriodStart" if grain=="day" else f"date_trunc('{grain}', ChargePeriodStart)"
    sql=(f"SELECT {bucket} AS bucket, ProviderName AS provider, "
         "sum(BilledCost) AS billed, sum(EffectiveCost) AS effective, "
         "count(DISTINCT ChargePeriodStart) AS observed_days, count(*) AS records "
         "FROM billing"+where+f" AND ProviderName IN ({marks}) GROUP BY 1,2 ORDER BY 1,2")
    observed=query(sql,(*params,*compared),rev)
    keyed={(pd.Timestamp(row.bucket).date(),str(row.provider)):row for row in observed.itertuples(index=False)}
    rows=[]
    for provider in compared:
        for day,expected in windows:
            row=keyed.get((day,provider))
            rows.append(dict(bucket=pd.Timestamp(day),provider=provider,
                billed=row.billed if row is not None else None,
                effective=row.effective if row is not None else None,
                observed_days=int(row.observed_days) if row is not None else 0,
                expected_days=expected,records=int(row.records) if row is not None else 0))
    return grain,pd.DataFrame(rows)


def provider_totals(observations):
    """Sum only observed values; preserve never-observed providers as unavailable."""
    rows=[]
    for provider,group in observations.groupby("provider",sort=False):
        rows.append({"provider":provider,"billed":group.billed.sum(min_count=1),
                     "effective":group.effective.sum(min_count=1),
                     "observed_days":int(group.observed_days.sum()),
                     "expected_days":int(group.expected_days.sum()),
                     "records":int(group.records.sum())})
    return pd.DataFrame(rows)


def provider_figure(observations, grain, measure, currency, provider_colours=None):
    if measure not in MEASURES:
        raise ValueError("Invalid cost measure")
    fig=go.Figure()
    fmt={"day":"%d %b %Y","month":"%b %Y","year":"%Y"}[grain]
    provider_colours=provider_colours or {}
    for i,(provider,group) in enumerate(observations.groupby("provider",sort=False)):
        y=[None if pd.isna(v) else float(v) for v in group[measure]]
        color=provider_colours.get(provider,COLORS.get(provider,SERIES[i%len(SERIES)]))
        fig.add_trace(go.Scatter(x=group.bucket,y=y,name=provider,mode="lines+markers",connectgaps=False,
            marker=dict(size=6),line=dict(width=2.4,color=color),
            customdata=list(zip(group.observed_days,group.expected_days,group.records)),
            hovertemplate="%{x|"+fmt+"}<br>"+currency+" %{y:,.2f}<br>"
                          "%{customdata[0]}/%{customdata[1]} days observed<br>%{customdata[2]:,} charge rows<extra>%{fullData.name}</extra>"))
    return fig.update_layout(title=f"Provider {measure} cost trend · "+{"day":"daily","month":"monthly","year":"yearly"}[grain],
                            hovermode="x unified",legend=dict(orientation="h",y=-.23,x=0)).update_xaxes(
        tickformat={"day":"%d %b","month":"%b %y","year":"%Y"}[grain]).update_yaxes(tickprefix=currency+" ",tickformat="~s")


def provider_recommendation(totals,measure):
    """Focus on observed cost and observation coverage, never inferred wastage."""
    observed=totals.loc[totals.records.gt(0)].sort_values(measure,ascending=False)
    incomplete=totals.loc[totals.observed_days.lt(totals.expected_days),"provider"].tolist()
    lead=None if observed.empty else observed.iloc[0]
    return lead,incomplete
