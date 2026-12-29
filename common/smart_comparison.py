"""Read-only prior-period KPI comparison, with explicit daily coverage guard."""
from dataclasses import dataclass
from common.smart_periods import (comparison_params, complete_provider_coverage,
                                 change_percent, period_label)

@dataclass(frozen=True)
class Indicator:
    text: str
    tone: str
    detail: str

@dataclass(frozen=True)
class PriorPeriod:
    params: tuple
    covered: bool
    reason: str

    @property
    def label(self):
        return period_label(self.params[1], self.params[2])

    def indicator(self, current, previous, lower_is_better=False, *, reason=None):
        if not self.covered:
            return Indicator("Prior period unavailable", "muted", self.reason)
        if reason is not None:
            return Indicator("Prior period unavailable", "muted", reason+" · "+self.label)
        change=change_percent(current, previous)
        return delta_indicator(change,self.label,lower_is_better)


def delta_indicator(change, prior_label, lower_is_better=False):
    if change is None:
        return Indicator("Prior period unavailable", "muted",
                         "Comparison requires full daily observations and a positive, finite prior value · "+prior_label)
    if abs(change)<0.05:
        return Indicator("0.0% vs prior period", "neutral", "Prior period: "+prior_label)
    arrow="↑" if change>0 else "↓"
    tone=("up-cost" if change>0 else "down-cost") if lower_is_better else "neutral"
    return Indicator(f"{arrow} {abs(change):.1f}% vs prior period",tone,"Prior period: "+prior_label)


def prior_period(ctx, query, providers=None):
    """Preserve all filters; compare only when each provider has every calendar day.

    Caller supplies providers when parameters include additional drill constraints.
    Queries run through the current dataset's existing revision-aware adapter.
    """
    where,params,rev,_=ctx
    params=tuple(params)
    prev=comparison_params(params)
    providers=tuple(params[3:] if providers is None else providers)
    days=(params[2]-params[1]).days+1
    sql=("SELECT ProviderName AS provider, COUNT(DISTINCT ChargePeriodStart) AS observed_days "
         "FROM billing"+where+" GROUP BY ProviderName")
    for label, p in (("Selected",params),("Previous",prev)):
        frame=query(sql,p,rev)
        rows=frame.itertuples(index=False,name=None)
        if not complete_provider_coverage(rows,providers,days):
            return PriorPeriod(prev,False,f"{label} period lacks daily observations for one or more selected providers in this scope. Prior period: {period_label(prev[1],prev[2])}")
    return PriorPeriod(prev,True,"Both periods have daily observations for all selected providers.")
