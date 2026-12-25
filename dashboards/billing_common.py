from datetime import date
from pathlib import Path
from typing import Iterable, Optional, Sequence, Tuple

import pandas as pd
import plotly.express as px
import streamlit as st

import database
from utils.theme import (
    LIGHT_CHART_COLORS,
    style_dashboard_plotly_chart,
    style_section_header,
)


@st.cache_resource(show_spinner="Loading billing data...")
def _load_billing_cached(database_mtime_ns: int, database_size: int) -> pd.DataFrame:
    frame = database.get_billing()
    if frame.empty:
        raise RuntimeError("The billing table is empty.")
    frame["ChargePeriodStart"] = pd.to_datetime(frame["ChargePeriodStart"])
    return frame


def load_billing() -> pd.DataFrame:
    """Return one shared in-memory billing frame, refreshed when DuckDB changes."""
    database_path = Path(database.DATABASE_PATH)
    database_stat = database_path.stat()
    return _load_billing_cached(database_stat.st_mtime_ns, database_stat.st_size)


def filter_billing(
    frame: pd.DataFrame,
    date_range: Optional[Tuple[date, date]],
    providers: Iterable[str],
    regions: Iterable[str],
    services: Iterable[str],
    business_units: Iterable[str],
    charge_categories: Iterable[str],
) -> pd.DataFrame:
    if date_range is None:
        return frame.iloc[0:0].copy()
    start, end = date_range
    return frame.loc[
        frame["ChargePeriodStart"].between(
            pd.Timestamp(start), pd.Timestamp(end)
        )
        & frame["ProviderName"].isin(list(providers))
        & frame["RegionName"].isin(list(regions))
        & frame["ServiceName"].isin(list(services))
        & frame["BusinessUnit"].isin(list(business_units))
        & frame["ChargeCategory"].isin(list(charge_categories))
    ]


def render_filter_sidebar(
    frame: pd.DataFrame,
    key_prefix: str,
    include_service: bool = True,
) -> Tuple[
    Optional[Tuple[date, date]],
    Sequence[str],
    Sequence[str],
    Sequence[str],
    Sequence[str],
    Sequence[str],
]:
    dates = frame["ChargePeriodStart"].dt.date
    first, last = dates.min(), dates.max()
    date_range = st.date_input(
        "Date range",
        value=(first, last),
        min_value=first,
        max_value=last,
        key=f"{key_prefix}_date",
    )
    providers = sorted(frame["ProviderName"].unique())
    regions = sorted(frame["RegionName"].unique())
    services = sorted(frame["ServiceName"].unique())
    units = sorted(frame["BusinessUnit"].unique())
    categories = sorted(frame["ChargeCategory"].unique())

    selected_providers = st.multiselect(
        "Cloud provider", providers, default=providers,
        key=f"{key_prefix}_providers",
    )
    selected_regions = st.multiselect(
        "Region", regions, default=regions,
        key=f"{key_prefix}_regions",
    )
    selected_services = (
        st.multiselect("Service", services, default=services,
                       key=f"{key_prefix}_services")
        if include_service else services
    )
    selected_units = st.multiselect(
        "Business unit", units, default=units,
        key=f"{key_prefix}_units",
    )
    selected_categories = st.multiselect(
        "Charge category", categories, default=categories,
        key=f"{key_prefix}_categories",
    )

    if isinstance(date_range, (tuple, list)) and len(date_range) == 2:
        if isinstance(date_range[0], date) and isinstance(date_range[1], date):
            normalized_range = (date_range[0], date_range[1])
        else:
            normalized_range = None
    else:
        normalized_range = None
    return (
        normalized_range,
        selected_providers,
        selected_regions,
        selected_services,
        selected_units,
        selected_categories,
    )


def monthly_cost(frame: pd.DataFrame) -> pd.DataFrame:
    if frame.empty:
        return pd.DataFrame(columns=["month", "BilledCost", "EffectiveCost"])
    result = frame.copy()
    result["month"] = result["ChargePeriodStart"].dt.to_period("M").dt.to_timestamp()
    return (
        result.groupby("month", as_index=False)[["BilledCost", "EffectiveCost"]]
        .sum()
        .sort_values("month")
    )


def service_cost_breakdown(frame: pd.DataFrame) -> pd.DataFrame:
    """Summarize effective cost and unit metrics for each service."""
    columns = [
        "ServiceName",
        "EffectiveCost",
        "Resources",
        "Records",
        "Share",
        "CostPerResource",
        "CostPerRecord",
    ]
    if frame.empty:
        return pd.DataFrame(columns=columns)

    result = (
        frame.groupby("ServiceName", as_index=False)
        .agg(
            EffectiveCost=("EffectiveCost", "sum"),
            Resources=("ResourceId", "nunique"),
            Records=("ResourceId", "size"),
        )
        .sort_values("EffectiveCost", ascending=False)
    )
    total = float(result["EffectiveCost"].sum())
    result["Share"] = result["EffectiveCost"] / total if total else 0.0
    result["CostPerResource"] = result["EffectiveCost"] / result["Resources"]
    result["CostPerRecord"] = result["EffectiveCost"] / result["Records"]
    return result[columns].reset_index(drop=True)


def add_monthly_line(frame: pd.DataFrame, title: str) -> None:
    style_section_header(title)
    if frame.empty:
        st.info("No records match the selected filters.")
        return
    chart_frame = frame.rename(
        columns={
            "BilledCost": "Billed Cost",
            "EffectiveCost": "Effective Cost",
        }
    )
    figure = px.line(
        chart_frame,
        x="month",
        y=["Billed Cost", "Effective Cost"],
        markers=True,
        color_discrete_sequence=LIGHT_CHART_COLORS,
    )
    figure.update_layout(
        xaxis_title="Month",
        yaxis_title="Cost (USD)",
        hovermode="x unified",
        legend_title_text="",
    )
    figure.update_xaxes(tickformat="%b %Y")
    figure.update_yaxes(tickprefix="$", separatethousands=True)
    figure.update_traces(
        hovertemplate="%{x|%B %Y}<br>%{fullData.name}: $%{y:,.2f}<extra></extra>"
    )
    st.plotly_chart(style_dashboard_plotly_chart(figure), width="stretch")
