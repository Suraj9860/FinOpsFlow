"""Shared executive-style cover for all analytical dashboard pages.

Cards, chart pairs and findings render into pre-created containers, so page
controls can be evaluated later without moving the analytical cover below them.
"""
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from common.premium_theme import kpi, insight_panels, palette
from common.presentation import chart, compact, COLORS, SERIES
from common.management_reporting import kpi_snapshot

TONES = ("blue","green","purple","amber")


class DashboardOverview:
    def __init__(self):
        self.cards_area = st.container()
        self.charts_area = st.container(key="dashboard_cover_charts")
        self.insights_area = st.container(key="dashboard_cover_insights")
        self.report_area = st.container()
        self.report_kpis = ()

    def cards(self, items, comparisons=None):
        """Four (label, formatted value, explanatory note) triples."""
        if len(items) != 4:
            raise ValueError("Dashboard overview needs exactly four cards")
        comparisons = [None]*4 if comparisons is None else comparisons
        if len(comparisons)!=4:
            raise ValueError("Dashboard overview needs four comparison entries")
        self.report_kpis=kpi_snapshot(items,comparisons)
        for col, item, tone, comparison in zip(self.cards_area.columns(4), items, TONES, comparisons):
            kpi(col, *item, tone, "",comparison=comparison)

    def charts(self, primary, secondary, caption=None):
        left,right=self.charts_area.columns([3,2],gap="medium")
        with left:
            chart(primary,315)
        with right:
            chart(secondary,315)
        if caption:
            self.charts_area.caption(caption)

    def insights(self, findings, caption=None):
        left,right=self.insights_area.columns([1,1.12],gap="medium")
        insight_panels(left,right,findings)
        if caption:
            self.insights_area.caption(caption)


def empty_chart(title, message):
    fig=go.Figure()
    fig.add_annotation(text=message, x=.5,y=.5,xref="paper",yref="paper",showarrow=False,
                       font=dict(color=palette()["muted"],size=14))
    return fig.update_layout(title=title,xaxis=dict(visible=False),yaxis=dict(visible=False))


def trend_chart(months, values, currency, title, name="Net cost", daily=False):
    fig=go.Figure(go.Scatter(x=months,y=values,mode="lines+markers",name=name,
                  line=dict(color="#42d4ff",width=3),marker=dict(size=7,color="#69deff",line=dict(width=1,color="#c0f3ff")),
                  fill="tozeroy",fillcolor="rgba(124,77,255,.25)",
                  hovertemplate=("%{x|%d %b %Y}<br>" if daily else "%{x|%b %Y}<br>")+currency+" %{y:,.2f}<extra></extra>"))
    if daily and len(months):
        dates=pd.to_datetime(months)
        fig.update_xaxes(range=[dates.min()-pd.Timedelta(days=1),dates.max()+pd.Timedelta(days=1)])
    return fig.update_layout(title=title,showlegend=False,hovermode="x unified").update_xaxes(tickformat="%d %b" if daily else "%b %y").update_yaxes(tickprefix=currency+" ",tickformat="~s")


def distribution_chart(labels, values, currency, title, center_label="Net cost"):
    """Pie only for nonnegative amounts. Use signed bars for credits/zero totals."""
    data=pd.DataFrame({"label":list(labels),"value":list(values)}).dropna(subset=["value"])
    if data.empty:
        return empty_chart(title,"No matching categories")
    data["label"]=data.label.astype(str)
    # No invalid pies or silently dropping negatives. Preserve every group.
    colors=[COLORS.get(label,SERIES[i%len(SERIES)]) for i,label in enumerate(data.label)]
    if data.value.ge(0).all() and data.value.sum()>0 and len(data)<=6:
        total=float(data.value.sum())
        legend=[f"{label} · {float(value)/total:.1%}" for label,value in data.itertuples(index=False,name=None)]
        fig=go.Figure(go.Pie(labels=legend,values=data.value,hole=.65,sort=False,textinfo="none",
            marker=dict(colors=colors,line=dict(color=palette()["surface"],width=1)),
            customdata=data.label,hovertemplate="%{customdata}<br>"+currency+" %{value:,.2f}<br>%{percent}<extra></extra>"))
        fig.add_annotation(x=.5,y=.5,xref="paper",yref="paper",showarrow=False,
                           text="<b>"+compact(total,currency)+"</b><br>"+center_label,font=dict(size=13))
        fig.update_layout(legend=dict(orientation="h",x=.5,xanchor="center",y=-.08))
    else:
        data=data.assign(color=colors)
        fig=go.Figure(go.Bar(x=data.label,y=data.value,marker_color=data.color,
                hovertemplate="%{x}<br>"+currency+" %{y:,.2f}<extra></extra>"))
        fig.update_yaxes(tickprefix=currency+" ",tickformat="~s")
    return fig.update_layout(title=title)


def flagged_distribution(flagged):
    title="Flagged days by severity"
    if flagged.empty:
        return empty_chart(title,"No days met the selected review policy")
    counts=flagged.severity.value_counts()
    colors={"High review priority":"#fb7185","Review":"#ffb140"}
    fig=go.Figure(go.Pie(labels=counts.index,values=counts.values,hole=.65,sort=False,
        marker=dict(colors=[colors.get(str(x),"#a485ff") for x in counts.index]),
        textinfo="none",hovertemplate="%{label}<br>%{value} days<extra></extra>"))
    fig.add_annotation(x=.5,y=.5,xref="paper",yref="paper",showarrow=False,text=f"<b>{len(flagged)}</b><br>Flagged days")
    return fig.update_layout(title=title,legend=dict(orientation="h",x=.5,xanchor="center",y=-.08))
