"""Reusable financial aggregation and validation helpers for FinOpsFlow."""

import math
from typing import Sequence, Union

import pandas as pd


def aggregate_costs_by_category(
    cloud_costs: pd.DataFrame,
    categories: Union[str, Sequence[str]],
) -> pd.DataFrame:
    """Sum cloud costs by one or more dimensions and rank highest first."""
    category_columns = [categories] if isinstance(categories, str) else list(categories)
    cost_column = "total_cloud_cost_usd"
    result_columns = category_columns + [cost_column]

    if cloud_costs.empty:
        return pd.DataFrame(columns=result_columns)
    if not category_columns:
        raise ValueError("At least one category is required for cost aggregation.")

    grouped = (
        cloud_costs.groupby(category_columns, as_index=False, dropna=False)["cost_usd"]
        .sum()
        .rename(columns={"cost_usd": cost_column})
    )
    return grouped.sort_values(
        [cost_column] + category_columns,
        ascending=[False] + [True] * len(category_columns),
        ignore_index=True,
    )


def calculate_allocation_percentages(
    category_costs: pd.Series,
    total_cost: float,
    decimal_places: int = 2,
) -> pd.Series:
    """Return rounded category shares that total 100% when spend is positive."""
    if decimal_places < 0:
        raise ValueError("decimal_places must be zero or greater.")
    if total_cost <= 0 or category_costs.empty:
        return pd.Series(0.0, index=category_costs.index)

    # Allocate rounding units by largest remainder so displayed shares reconcile.
    units_per_percent = 10 ** decimal_places
    total_units = 100 * units_per_percent
    exact_units = category_costs / total_cost * total_units
    rounded_units = exact_units.apply(math.floor)
    remaining_units = int(total_units - rounded_units.sum())
    if remaining_units > 0:
        remainder = exact_units - rounded_units
        recipients = remainder.sort_values(ascending=False).index[:remaining_units]
        rounded_units.loc[recipients] += 1
    return rounded_units.astype(float) / units_per_percent


def aggregate_monthly_costs(cloud_costs: pd.DataFrame) -> pd.DataFrame:
    """Return cloud costs grouped by calendar month."""
    result_columns = ["month", "total_cloud_cost_usd"]
    if cloud_costs.empty:
        return pd.DataFrame(
            {
                "month": pd.Series(dtype="datetime64[ns]"),
                "total_cloud_cost_usd": pd.Series(dtype="float64"),
            }
        )

    monthly_costs = cloud_costs.copy()
    monthly_costs["month"] = (
        pd.to_datetime(monthly_costs["date"]).dt.to_period("M").dt.to_timestamp()
    )
    return (
        monthly_costs.groupby("month", as_index=False)["cost_usd"]
        .sum()
        .rename(columns={"cost_usd": "total_cloud_cost_usd"})
        .sort_values("month", ignore_index=True)
    )[result_columns]


def validate_cost_reconciliation(
    total_cost: float,
    grouped_costs: Sequence[pd.DataFrame],
    tolerance: float = 0.01,
) -> None:
    """Raise an error if any grouped view does not add up to total spend."""
    for grouped in grouped_costs:
        grouped_total = (
            float(grouped["total_cloud_cost_usd"].sum())
            if not grouped.empty
            else 0.0
        )
        if not math.isclose(
            grouped_total,
            total_cost,
            rel_tol=1e-12,
            abs_tol=tolerance,
        ):
            raise ValueError(
                "Grouped cloud cost total {0:.2f} does not reconcile with "
                "filtered total {1:.2f}.".format(grouped_total, total_cost)
            )
