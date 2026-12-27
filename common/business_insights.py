"""Filter-aware explanatory findings, recommended actions and session reports.

The builders consume the results already displayed by each dashboard. They
perform no additional warehouse queries and make no causal or savings claims.
"""
import csv
from datetime import datetime, timezone
from decimal import Decimal
from io import StringIO
import json
import math

from common.optimization import recommendation

PAGES = (
    "Executive Overview", "Cloud Cost Analysis", "Unit Economics",
    "Cost Allocation", "Anomaly Detection", "Cost Optimization",
)
FIELDS = (
    "dashboard", "period_start", "period_end", "currency", "providers",
    "cost_basis", "scope_and_assumptions", "warehouse_revision",
    "generated_at_utc", "provenance", "finding", "business_insight",
    "recommended_action", "business_impact",
)


def _finite(value):
    try:
        return math.isfinite(float(value))
    except (ValueError, TypeError, OverflowError):
        return False


def amount(value, currency, digits=2):
    return f"{currency} {float(value):,.{digits}f}" if _finite(value) else "N/A"


def cent_amount(value, currency):
    return f"{currency} {Decimal(int(value)) / 100:,.2f}"


def pct(part, total):
    return 100 * float(part) / float(total) if _finite(part) and _finite(total) and total > 0 else None


def percent(value):
    return f"{value:,.2f}%" if _finite(value) else "N/A"


def finding(title, observation, action, impact):
    return {
        "finding": title, "business_insight": observation,
        "recommended_action": action, "business_impact": impact,
    }


def ranked_positive(frame, column):
    return frame.loc[frame[column].gt(0)].sort_values(column, ascending=False, kind="stable")


def executive_insights(k, providers, services, monthly, currency):
    result = [finding(
        "Financial exposure",
        f"{int(k.records):,} billing records represent {amount(k.effective,currency)} net effective cost "
        f"and {amount(k.billed,currency)} net billed cost. Their accounting difference is "
        f"{amount(k.billed-k.effective,currency)}, not verified savings.",
        "Reconcile billed and effective cost with finance records before setting spend targets.",
        "Provides a consistent portfolio baseline for financial planning.")]
    pos = ranked_positive(providers, "effective")
    if not pos.empty:
        top = pos.iloc[0]
        result.append(finding("Provider concentration",
            f"{top.category} leads positive net provider cost with {amount(top.effective,currency)} "
            f"({percent(pct(top.effective,pos.effective.sum()))} of positive-net provider group costs).",
            f"Review {top.category} service mix, commitments and pricing with the cloud owner.",
            "Directs management attention to the largest cost exposure, not a measured waste estimate."))
    else:
        result.append(finding("Nonpositive provider net costs",
            "No provider has positive net effective cost in this selection.",
            "Review credit and adjustment records before ranking expenditure.",
            "Prevents misleading percentage and cost concentration decisions."))
    if not monthly.empty and monthly.effective.notna().any():
        peak = monthly.loc[monthly.effective.idxmax()]
        result.append(finding("Highest observed monthly bucket",
            f"{peak.category:%B %Y} has the largest observed net effective cost "
            f"({amount(peak.effective,currency)}) within the selected dates. Edge months may be partial.",
            "Use the monthly variance tool to compare fully observed adjacent months and investigate drivers.",
            "Supports budget review without mistaking unequal or partial periods for growth."))
    pos = ranked_positive(services,"effective")
    if not pos.empty:
        top = pos.iloc[0]
        result.append(finding("Largest service exposure",
            f"{top.category} contributes {amount(top.effective,currency)} in positive net effective cost.",
            f"{recommendation(str(top.category))} Validate usage and performance before any change.",
            "Helps prioritize technical investigation before budget or architecture decisions."))
    return result


def cloud_insights(resources, measure, currency):
    label = "effective" if measure=="effective" else "billed"
    if measure not in ("effective","billed"):
        raise ValueError("Unknown cost measure.")
    result = [finding("Resource-level cost visibility",
        f"{len(resources):,} provider/service/resource groups total {amount(resources[measure].sum(),currency)} "
        f"in net {label} cost under all current drill-down filters.",
        "Review high-cost resource groups with their service and business owners.",
        "Supports accountability and targeted review, without treating spend as waste.")]
    pos = ranked_positive(resources,measure)
    if pos.empty:
        result.append(finding("No positive net resource groups",
            "There is no positive net resource group to rank in this filtered scope.",
            "Inspect credits, adjustments and source billing before proposing reductions.",
            "Avoids optimization based on an invalid positive-cost denominator."))
    else:
        lead = pos.iloc[0]
        top_share = pct(pos.head(5)[measure].sum(),pos[measure].sum())
        result.append(finding("Top resource cost concentration",
            f"The five largest positive-net groups (or all if fewer than five) represent "
            f"{percent(top_share)} of positive net group cost. Highest is "
            f"{lead.provider} / {lead.service} / {lead.resource} ({amount(lead[measure],currency)}).",
            f"Start with {lead.provider} / {lead.service}. {recommendation(str(lead.service))}",
            "Focuses investigation on material resource groups. This does not establish idle capacity."))
    negative = resources.loc[resources[measure].lt(0),measure]
    result.append(finding("Credits and negative groups",
        f"{len(negative):,} groups have negative net {label} cost "
        f"({amount(negative.sum(),currency)} combined).",
        "Inspect charge categories and credit timing separately from positive-cost opportunities.",
        "Keeps credits and billing corrections from inflating savings assumptions."))
    return result


def unit_insights(s, comparison, currency, selected_days, full_scope, revenue_enabled):
    days = int(s.observed_days)
    scope = ("all selected-currency providers" if full_scope else "a partial provider cost scope")
    result = [finding("Simulated activity efficiency",
        f"Effective cost per active user-day is {amount(s.cost_per_active_day,currency,4)} "
        f"and per 1,000 simulated API calls is {amount(s.cost_per_1000_calls,currency,4)} "
        f"over {days} of {selected_days} selected days, using {scope}. "
        "These are modeled activity denominators, not measured customers.",
        "Replace simulated user-day and request counts with reliable product telemetry before setting unit-cost targets.",
        "Creates a repeatable method for linking cloud spending to actual business activity."),
        finding("Premium versus standard economics",
        f"Modeled cost per premium user-day is {amount(s.cost_per_premium_day,currency,4)} "
        f"versus {amount(s.cost_per_standard_day,currency,4)} per standard user-day.",
        "Validate the relative allocation intensity using real workload or activity measurements.",
        "Supports fairer product-level cost allocation and pricing analysis.")]
    if comparison:
        value = comparison[2].get("cost_per_active_day")
        if _finite(value):
            result.append(finding("Modeled unit-cost change",
                f"Active user-day cost changed {value:+.2f}% from {comparison[0]:%b %Y} "
                f"to {comparison[1]:%b %Y} in the observed complete-month comparison.",
                "Compare changes in the cost numerator and simulated activity denominator before attributing the trend.",
                "Distinguishes a cost-efficiency indicator from absolute spend growth."))
    else:
        result.append(finding("Trend comparison unavailable",
            "Two consecutive fully observed months are not available for the modeled unit-cost comparison.",
            "Select a longer complete billing period and confirm actual operational records.",
            "Avoids drawing trend conclusions from incomplete periods."))
    if revenue_enabled:
        contribution = int(s.premium_revenue_cents) - int(s.premium_cost_cents)
        result.append(finding("Illustrative premium contribution",
            f"Simulated premium revenue less allocated cloud cost is {cent_amount(contribution,currency)}. "
            "It excludes non-cloud expenses and is not profit or gross margin.",
            "Validate actual subscription revenue and all relevant operating costs before a profitability assessment.",
            "Separates a cloud contribution scenario from a complete financial result."))
    return result


def allocation_insights(summary, audit, currency, method):
    source = sum(int(v) for v in audit.source_cents)
    shared = sum(int(v) for v in audit.shared_pool_cents)
    distributed = sum(int(v) for v in audit.shared_distributed_cents)
    retained = sum(int(v) for v in audit.retained_cents)
    unassigned = sum(int(v) for v in audit.unassigned_cents)
    unassigned_months = int(audit.unassigned_cents.ne(0).sum())
    retained_months = int(audit.retained_cents.ne(0).sum())
    invalid = int(audit.variance_cents.ne(0).sum())
    result = [finding("Shared-cost showback",
        f"Selected net source cost is {cent_amount(source,currency)}; the signed shared pool "
        f"is {cent_amount(shared,currency)}, of which {cent_amount(distributed,currency)} "
        f"is distributed using {method}. These are modeled showback values.",
        "Agree the allocation method and cost drivers with business-unit owners before chargeback.",
        "Improves transparency and ownership of common infrastructure expenses.")]
    named = summary.loc[summary.kind.eq("Business unit")]
    pos = ranked_positive(named,"total_cents")
    if not pos.empty:
        top=pos.iloc[0]
        result.append(finding("Largest positive modeled business-unit cost",
            f"{top.unit} has the largest positive modeled total ({cent_amount(top.total_cents,currency)}), "
            "including direct and distributed shared costs.",
            f"Review the underlying services and allocation weights with {top.unit} before changing budgets.",
            "Provides a basis for cost-owner discussions, not an invoice or blame assignment."))
    result.append(finding("Ownership and retained shared cost",
        f"Net unassigned cost is {cent_amount(unassigned,currency)} across {unassigned_months} "
        f"month(s) with nonzero net unassigned amounts. Retained shared cost is "
        f"{cent_amount(retained,currency)} across {retained_months} month(s) with nonzero retained amounts. "
        "Zero net values do not prove every charge was tagged or distributed.",
        "Correct missing ownership labels and review months without eligible allocation weights.",
        "Reduces unattributed amounts and makes future showback more auditable."))
    result.append(finding("Reconciliation control",
        f"{len(audit)-invalid}/{len(audit)} observed monthly buckets reconcile exactly to source cents.",
        "Investigate any variance before reporting. Retain the allocation policy and monthly evidence.",
        "Protects the integrity of cost reporting; balancing alone does not verify policy fairness."))
    return result


def anomaly_insights(scored, flagged, calendar_days, currency, method):
    observed=len(scored)
    evaluated=int(scored.evaluated.sum())
    count=len(flagged)
    result=[finding("Detection coverage",
        f"{method} evaluated {evaluated} of {observed} observed days out of {calendar_days} "
        f"selected calendar days; {count} day(s) met the review policy"
        + (f" ({percent(pct(count,evaluated))} of evaluated days)." if evaluated else "."),
        "Review unavailable history, missing days and threshold settings before relying on the queue.",
        "Distinguishes screened observations from unevaluated or unobserved days.")]
    if flagged.empty:
        result.append(finding("No flagged days",
            "No day met this policy. The absence of flags is not evidence that billing is error-free.",
            "Continue routine billing checks and reassess sensitivity against known events.",
            "Avoids false assurance from an empty review queue."))
    else:
        up=flagged.loc[flagged.delta.gt(0),"delta"].sum()
        down=abs(flagged.loc[flagged.delta.lt(0),"delta"].sum())
        top=flagged.loc[flagged.delta.abs().idxmax()]
        result.append(finding("Largest flagged daily deviation",
            f"{top.day:%Y-%m-%d} had the largest absolute flagged deviation: "
            f"{amount(top.delta,currency)} signed difference versus its modeled baseline.",
            "Inspect that day in the investigation queue. Compare resource activity, releases, rates and credits with source records.",
            "Prioritizes investigation by financial magnitude without assuming causality."))
        result.append(finding("Aggregate flagged differences",
            f"Upward differences total {amount(up,currency)}; downward magnitude totals "
            f"{amount(down,currency)}. These are deviations from modeled baselines, not recoverable losses or savings.",
            "Assign an owner to each material flag and document confirmed causes or valid business events.",
            "Enables a documented exception-management process."))
    return result


def optimization_insights(services, scenario, currency):
    pos=ranked_positive(services,"cost")
    result=[]
    if not pos.empty:
        top=pos.iloc[0]
        result.append(finding("Cost-based investigation priority",
            f"{top.provider} / {top.service} has the highest positive net effective cost "
            f"({amount(top.cost,currency)}) across the main selection; the top five account for "
            f"{percent(pct(pos.head(5).cost.sum(),pos.cost.sum()))} of positive net provider/service costs.",
            f"{recommendation(str(top.service))} Validate workload needs and contractual pricing.",
            "Concentrates review effort on large service costs rather than claiming a measured savings opportunity."))
    else:
        result.append(finding("No positive net service costs",
            "There are no positive net service groups to prioritize in the main selection.",
            "Inspect billing credits and adjustments before constructing savings scenarios.",
            "Prevents unjustified optimization assumptions."))
    if scenario is None:
        result.append(finding("Scenario not available",
            "No valid completed monthly savings scenario is available for the current controls.",
            "Select a fully observed monthly baseline and eligible services, then enter reduction assumptions.",
            "Ensures the business case is based on an explicit and reproducible scenario."))
        return result
    month,basis,rows,s = scenario
    result.append(finding("Hypothetical monthly and annual impact",
        f"For {month:%b %Y} {basis.lower()} and {len(rows)} selected service groups, "
        f"modeled monthly reduction is {cent_amount(s['monthly_reduction_cents'],currency)}; "
        f"annualized gross reduction is {cent_amount(s['annualized_reduction_cents'],currency)} "
        f"and remaining monthly net cost is {cent_amount(s['projected_monthly_cents'],currency)}. "
        "Annualization repeats the same month 12 times and assumes unchanged activity and credits.",
        "Test the reduction assumptions against utilization evidence, contractual rates and service reliability.",
        "Quantifies a sensitivity scenario, not a forecast or actual savings commitment."))
    if rows and rows[0]["reduction_cents"]>0:
        top=rows[0]
        result.append(finding("Highest modeled reduction",
            f"{top['provider']} / {top['service']} has the largest hypothetical selected-service reduction "
            f"({cent_amount(top['reduction_cents'],currency)} per month at {top['rate']}%).",
            top["investigation"]+" Validate costs and performance in a controlled review.",
            "Suggests an assumption-based order for engineering investigation."))
    payback=s["payback_months"]
    result.append(finding("Implementation business case",
        f"With one-time implementation cost {cent_amount(s['implementation_cents'],currency)}, "
        f"first-year net scenario benefit is {cent_amount(s['first_year_net_benefit_cents'],currency)}. "
        f"Simple scenario payback: {payback:,.2f} months." if payback is not None else
        f"With one-time implementation cost {cent_amount(s['implementation_cents'],currency)}, "
        "zero modeled monthly reduction means no finite payback can be estimated.",
        "Estimate real change effort, recurring costs, delivery risk and expected benefit before approval.",
        "Compares scenario benefits and upfront effort; no discounting or future certainty is implied."))
    return result


def make_report(page, params, revision, basis, scope, findings, generated_at=None, provenance="Synthetic development billing"):
    if page not in PAGES or not findings:
        raise ValueError("Unknown dashboard or empty insights.")
    stamp = generated_at or datetime.now(timezone.utc).isoformat(timespec="seconds")
    scope_text = json.dumps(scope, default=str, ensure_ascii=False, sort_keys=True)
    metadata = {
        "dashboard":page, "period_start":str(params[1]), "period_end":str(params[2]),
        "currency":str(params[0]), "providers":", ".join(map(str,params[3:])),
        "cost_basis":basis, "scope_and_assumptions":scope_text,
        "warehouse_revision":str(revision), "generated_at_utc":stamp,
        "provenance":provenance+"; interpretation and modeled assumptions only",
    }
    return [{**metadata, **row} for row in findings]


def combine_reports(snapshots, revision):
    """Newest successful report for each visited page, excluding old warehouse revisions."""
    return [row for page in PAGES for row in snapshots.get(page,[])
            if row["dashboard"]==page and row["warehouse_revision"]==str(revision)]


def csv_report(rows):
    # Neutralize spreadsheet formula prefixes in text from scope or source labels.
    def safe(value):
        s=str(value)
        return "'"+s if s.lstrip().startswith(("=", "+", "-", "@")) else s
    out=StringIO(newline="")
    writer=csv.DictWriter(out,fieldnames=FIELDS)
    writer.writeheader()
    for row in rows:
        writer.writerow({key:safe(row[key]) for key in FIELDS})
    return out.getvalue().encode("utf-8-sig")


def render_insights(page, params, revision, basis, scope, findings):
    import streamlit as st
    st.divider()
    st.header("Business insights & recommended actions")
    st.caption(f"{params[1]} to {params[2]} · {params[0]} · {basis} · "
               f"{', '.join(map(str,params[3:]))}. Derived from the current displayed analysis; "
               "billing interpretation and modeled assumptions are not verified business outcomes.")
    if scope:
        with st.expander("Analysis scope and assumptions"):
            for name,value in scope.items():
                st.write(f"{name}: {value}")
    for row in findings:
        with st.container(border=True):
            st.markdown("**"+row["finding"]+"**")
            st.write(row["business_insight"])
            st.markdown("**Recommended action**")
            st.write(row["recommended_action"])
            st.markdown("**Business impact**")
            st.write(row["business_impact"])
    from common.sql_analytics import provenance
    report=make_report(page,params,revision,basis,scope,findings,provenance=provenance())
    key="finops048_insight_reports"
    snapshots=dict(st.session_state.get(key,{}))
    snapshots[page]=report
    st.session_state[key]=snapshots
    combined=combine_reports(snapshots,revision)
    visited=len({row["dashboard"] for row in combined})
    a,b=st.columns(2)
    slug=page.lower().replace(" ","_")
    a.download_button("Export this dashboard's insights",csv_report(report),
                      f"finopsflow_insights_{slug}.csv","text/csv",key="insights048_"+slug)
    b.download_button(f"Export visited dashboards ({visited}/6)",csv_report(combined),
                      "finopsflow_visited_dashboard_insights.csv","text/csv",key="insights048_combined_"+slug)
    st.caption("The combined CSV includes each visited dashboard's last successful report in "
               "this browser session for the current warehouse version. Filters and assumptions may "
               "differ between pages; each CSV row records its own scope and generation time.")
