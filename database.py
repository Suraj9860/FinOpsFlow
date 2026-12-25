"""Shared DuckDB database access for FinOpsFlow."""

import math
from pathlib import Path
from typing import Optional, Sequence, Union

import duckdb
import pandas as pd


PROJECT_DIR = Path(__file__).resolve().parent
DATABASE_PATH = PROJECT_DIR / "finopsflow.duckdb"
CLOUD_COSTS_CSV = PROJECT_DIR / "data" / "cloud_costs.csv"
BUSINESS_METRICS_CSV = PROJECT_DIR / "data" / "business_metrics.csv"
BILLING_CSV = PROJECT_DIR / "data" / "FinOpsFlow_Billing.csv"

BILLING_COLUMNS = [
    "ChargePeriodStart",
    "ProviderName",
    "ServiceName",
    "RegionName",
    "ResourceId",
    "BillingCurrency",
    "BilledCost",
    "EffectiveCost",
    "ChargeCategory",
    "BusinessUnit",
]

CLOUD_COST_COLUMNS = [
    "record_id",
    "date",
    "cloud_provider",
    "service",
    "department",
    "team",
    "project",
    "cost_usd",
]
BUSINESS_METRIC_COLUMNS = [
    "date",
    "department",
    "team",
    "project",
    "active_users",
    "transactions",
]


def get_connection(
    db_path: Union[str, Path] = DATABASE_PATH,
) -> duckdb.DuckDBPyConnection:
    """Open and return a connection to the shared project database."""
    return duckdb.connect(str(db_path))


def _read_csv(
    csv_path: Union[str, Path], required_columns: Sequence[str]
) -> pd.DataFrame:
    """Read a CSV after checking that it exists and has the required columns."""
    path = Path(csv_path)
    if not path.is_file():
        raise FileNotFoundError("Required data file was not found: {0}".format(path))

    try:
        frame = pd.read_csv(path)
    except (pd.errors.EmptyDataError, pd.errors.ParserError, UnicodeDecodeError) as error:
        raise ValueError("Could not read data file '{0}': {1}".format(path, error)) from error

    missing_columns = [column for column in required_columns if column not in frame.columns]
    if missing_columns:
        raise ValueError(
            "Data file '{0}' is missing required columns: {1}".format(
                path, ", ".join(missing_columns)
            )
        )
    if frame.empty:
        raise ValueError("Data file '{0}' contains no records.".format(path))

    # Ignore extra CSV columns so the database schema remains predictable.
    return frame[required_columns].copy()


def _validate_text_columns(frame: pd.DataFrame, columns: Sequence[str], label: str) -> None:
    """Ensure text fields contain useful values rather than blanks."""
    for column in columns:
        frame[column] = frame[column].astype("string").str.strip()
        blank_values = frame[column].isna() | frame[column].eq("")
        if blank_values.any():
            raise ValueError(
                "{0} contains missing or blank values in '{1}'.".format(label, column)
            )


def preprocess_cloud_costs(frame: pd.DataFrame) -> pd.DataFrame:
    """Normalize and validate an uploaded cloud-cost CSV frame."""
    cleaned = frame.copy()
    cleaned.columns = [str(column).strip() for column in cleaned.columns]
    if cleaned.columns.duplicated().any():
        raise ValueError("Cloud cost data has duplicate column names.")

    missing_columns = [
        column for column in CLOUD_COST_COLUMNS if column not in cleaned.columns
    ]
    if missing_columns:
        raise ValueError(
            "Cloud cost data is missing required columns: {0}".format(
                ", ".join(missing_columns)
            )
        )

    cleaned = cleaned[CLOUD_COST_COLUMNS].copy()
    cleaned = cleaned.loc[~cleaned.isna().all(axis=1)].copy()
    if cleaned.empty:
        raise ValueError("Cloud cost data contains no records.")

    _validate_text_columns(
        cleaned,
        ["record_id", "cloud_provider", "service", "department", "team", "project"],
        "Cloud costs",
    )

    parsed_dates = pd.to_datetime(cleaned["date"], errors="coerce")
    invalid_dates = parsed_dates.isna()
    if invalid_dates.any():
        raise ValueError(
            "Cloud costs contain {0} invalid date value(s).".format(
                int(invalid_dates.sum())
            )
        )
    cleaned["date"] = parsed_dates.dt.date

    values = pd.to_numeric(cleaned["cost_usd"], errors="coerce")
    invalid_values = values.isna() | ~values.map(math.isfinite) | values.lt(0)
    if invalid_values.any():
        raise ValueError(
            "Cloud costs column 'cost_usd' must contain finite non-negative numbers."
        )
    cleaned["cost_usd"] = values.astype("float64")

    if cleaned["record_id"].duplicated().any():
        raise ValueError("Cloud costs contain duplicate record_id values.")
    return cleaned.reset_index(drop=True)


def _convert_date_column(frame: pd.DataFrame, label: str) -> None:
    """Convert ISO date strings to Python date values for DuckDB DATE columns."""
    parsed_dates = pd.to_datetime(frame["date"], format="%Y-%m-%d", errors="coerce")
    invalid_dates = parsed_dates.isna()
    if invalid_dates.any():
        raise ValueError(
            "{0} contains {1} invalid date value(s); use YYYY-MM-DD.".format(
                label, int(invalid_dates.sum())
            )
        )
    frame["date"] = parsed_dates.dt.date


def _validate_numeric_column(
    frame: pd.DataFrame,
    column: str,
    label: str,
    integer_only: bool = False,
) -> None:
    """Check that numeric values are finite and non-negative."""
    values = pd.to_numeric(frame[column], errors="coerce")
    invalid_values = values.isna() | ~values.map(math.isfinite) | values.lt(0)
    if integer_only:
        invalid_values = invalid_values | values.mod(1).ne(0)
    if invalid_values.any():
        kind = "non-negative integers" if integer_only else "non-negative numbers"
        raise ValueError(
            "{0} column '{1}' must contain only {2}.".format(label, column, kind)
        )

    if integer_only:
        frame[column] = values.astype("int64")
    else:
        frame[column] = values.astype("float64")


def _read_cloud_costs(csv_path: Union[str, Path] = CLOUD_COSTS_CSV) -> pd.DataFrame:
    """Read cloud costs and validate required fields and values."""
    frame = _read_csv(csv_path, CLOUD_COST_COLUMNS)
    return preprocess_cloud_costs(frame)


def _read_business_metrics(
    csv_path: Union[str, Path] = BUSINESS_METRICS_CSV,
) -> pd.DataFrame:
    """Read business metrics and validate required fields and values."""
    frame = _read_csv(csv_path, BUSINESS_METRIC_COLUMNS)
    _validate_text_columns(frame, ["department", "team", "project"], "Business metrics")
    _convert_date_column(frame, "Business metrics")
    _validate_numeric_column(frame, "active_users", "Business metrics", integer_only=True)
    _validate_numeric_column(frame, "transactions", "Business metrics", integer_only=True)

    if frame.duplicated(subset=["date", "project"]).any():
        raise ValueError(
            "Business metrics contain more than one record for a project on the same date."
        )
    return frame


def _insert_frame(
    connection: duckdb.DuckDBPyConnection,
    table_name: str,
    frame_name: str,
    frame: pd.DataFrame,
    columns: Sequence[str],
) -> None:
    """Register a Pandas frame temporarily and insert its rows into DuckDB."""
    connection.register(frame_name, frame)
    try:
        selected_columns = ", ".join(columns)
        connection.execute(
            "INSERT INTO {0} ({1}) SELECT {1} FROM {2}".format(
                table_name, selected_columns, frame_name
            )
        )
    finally:
        connection.unregister(frame_name)


def _replace_cloud_costs(
    connection: duckdb.DuckDBPyConnection,
    cloud_costs: pd.DataFrame,
) -> None:
    """Replace the cloud-cost table contents inside the caller's transaction."""
    connection.execute(
        """
        CREATE TABLE IF NOT EXISTS cloud_costs (
            record_id VARCHAR PRIMARY KEY,
            date DATE NOT NULL,
            cloud_provider VARCHAR NOT NULL,
            service VARCHAR NOT NULL,
            department VARCHAR NOT NULL,
            team VARCHAR NOT NULL,
            project VARCHAR NOT NULL,
            cost_usd DOUBLE NOT NULL CHECK (cost_usd >= 0)
        )
        """
    )
    connection.execute("DELETE FROM cloud_costs")
    _insert_frame(
        connection, "cloud_costs", "_cloud_costs_frame",
        cloud_costs, CLOUD_COST_COLUMNS,
    )


def load_cloud_costs_frame(
    frame: pd.DataFrame,
    db_path: Union[str, Path] = DATABASE_PATH,
) -> int:
    """Validate uploaded cloud costs and atomically replace their database rows."""
    cloud_costs = preprocess_cloud_costs(frame)
    connection = get_connection(db_path)
    try:
        connection.execute("BEGIN TRANSACTION")
        try:
            _replace_cloud_costs(connection, cloud_costs)
            connection.execute("COMMIT")
        except Exception:
            connection.execute("ROLLBACK")
            raise
        return len(cloud_costs)
    finally:
        connection.close()


def load_data(
    cloud_costs_path: Union[str, Path] = CLOUD_COSTS_CSV,
    business_metrics_path: Union[str, Path] = BUSINESS_METRICS_CSV,
    db_path: Union[str, Path] = DATABASE_PATH,
) -> dict:
    """Validate both CSV files and refresh the shared database tables.

    Existing rows are replaced in one transaction, so running this function
    repeatedly does not append duplicate copies of the CSV data.
    """
    cloud_costs = _read_cloud_costs(cloud_costs_path)
    business_metrics = _read_business_metrics(business_metrics_path)

    connection = get_connection(db_path)
    try:
        connection.execute("BEGIN TRANSACTION")
        try:
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS business_metrics (
                    date DATE NOT NULL,
                    department VARCHAR NOT NULL,
                    team VARCHAR NOT NULL,
                    project VARCHAR NOT NULL,
                    active_users BIGINT NOT NULL CHECK (active_users >= 0),
                    transactions BIGINT NOT NULL CHECK (transactions >= 0),
                    PRIMARY KEY (date, project)
                )
                """
            )

            _replace_cloud_costs(connection, cloud_costs)
            connection.execute("DELETE FROM business_metrics")
            _insert_frame(
                connection, "business_metrics", "_business_metrics_frame",
                business_metrics, BUSINESS_METRIC_COLUMNS,
            )
            connection.execute("COMMIT")
        except Exception:
            connection.execute("ROLLBACK")
            raise

        return {
            "cloud_costs": len(cloud_costs),
            "business_metrics": len(business_metrics),
        }
    finally:
        connection.close()


def query_data(
    sql: str,
    parameters: Optional[Sequence] = None,
    db_path: Union[str, Path] = DATABASE_PATH,
) -> pd.DataFrame:
    """Run a SQL query and return its results as a Pandas DataFrame."""
    connection = get_connection(db_path)
    try:
        if parameters is None:
            return connection.execute(sql).fetchdf()
        return connection.execute(sql, parameters).fetchdf()
    finally:
        connection.close()


def get_cloud_costs(db_path: Union[str, Path] = DATABASE_PATH) -> pd.DataFrame:
    """Return all cloud cost records."""
    return query_data("SELECT * FROM cloud_costs ORDER BY date, record_id", db_path=db_path)


def get_business_metrics(
    db_path: Union[str, Path] = DATABASE_PATH,
) -> pd.DataFrame:
    """Return all business metrics records."""
    return query_data(
        "SELECT * FROM business_metrics ORDER BY date, department, team, project",
        db_path=db_path,
    )


def get_total_cloud_cost(db_path: Union[str, Path] = DATABASE_PATH) -> float:
    """Return the sum of all cloud costs in USD."""
    result = query_data(
        "SELECT COALESCE(SUM(cost_usd), 0) AS total_cost_usd FROM cloud_costs",
        db_path=db_path,
    )
    return float(result.loc[0, "total_cost_usd"])


def get_department_expenditure(
    db_path: Union[str, Path] = DATABASE_PATH,
) -> pd.DataFrame:
    """Return total cloud expenditure grouped by department."""
    return query_data(
        """
        SELECT department, SUM(cost_usd) AS total_cost_usd
        FROM cloud_costs
        GROUP BY department
        ORDER BY department
        """,
        db_path=db_path,
    )


def get_project_expenditure(
    db_path: Union[str, Path] = DATABASE_PATH,
) -> pd.DataFrame:
    """Return total cloud expenditure grouped by project."""
    return query_data(
        """
        SELECT project, SUM(cost_usd) AS total_cost_usd
        FROM cloud_costs
        GROUP BY project
        ORDER BY project
        """,
        db_path=db_path,
    )


def load_billing_data(
    billing_path: Union[str, Path] = BILLING_CSV,
    db_path: Union[str, Path] = DATABASE_PATH,
) -> int:
    """Load and validate the real FinOps billing export into DuckDB."""
    frame = _read_csv(billing_path, BILLING_COLUMNS)
    _validate_text_columns(
        frame,
        [
            "ProviderName",
            "ServiceName",
            "RegionName",
            "ResourceId",
            "BillingCurrency",
            "ChargeCategory",
            "BusinessUnit",
        ],
        "Billing data",
    )

    parsed_dates = pd.to_datetime(
        frame["ChargePeriodStart"], format="%Y-%m-%d", errors="coerce"
    )
    if parsed_dates.isna().any():
        raise ValueError("Billing data contains invalid ChargePeriodStart values.")
    frame["ChargePeriodStart"] = parsed_dates.dt.date

    for column in ("BilledCost", "EffectiveCost"):
        values = pd.to_numeric(frame[column], errors="coerce")
        invalid = values.isna() | ~values.map(math.isfinite)
        if invalid.any():
            raise ValueError("Billing data column '{0}' must contain finite numbers.".format(column))
        frame[column] = values.astype("float64")

    connection = get_connection(db_path)
    try:
        connection.execute("BEGIN TRANSACTION")
        try:
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS billing (
                    ChargePeriodStart DATE NOT NULL,
                    ProviderName VARCHAR NOT NULL,
                    ServiceName VARCHAR NOT NULL,
                    RegionName VARCHAR NOT NULL,
                    ResourceId VARCHAR NOT NULL,
                    BillingCurrency VARCHAR NOT NULL,
                    BilledCost DOUBLE NOT NULL,
                    EffectiveCost DOUBLE NOT NULL,
                    ChargeCategory VARCHAR NOT NULL,
                    BusinessUnit VARCHAR NOT NULL
                )
                """
            )
            connection.execute("DELETE FROM billing")
            connection.register("_billing_frame", frame)
            connection.execute(
                """
                INSERT INTO billing (
                    ChargePeriodStart, ProviderName, ServiceName, RegionName,
                    ResourceId, BillingCurrency, BilledCost, EffectiveCost,
                    ChargeCategory, BusinessUnit
                )
                SELECT
                    ChargePeriodStart, ProviderName, ServiceName, RegionName,
                    ResourceId, BillingCurrency, BilledCost, EffectiveCost,
                    ChargeCategory, BusinessUnit
                FROM _billing_frame
                """
            )
            connection.unregister("_billing_frame")
            connection.execute("COMMIT")
        except Exception:
            connection.execute("ROLLBACK")
            raise
        return len(frame)
    finally:
        connection.close()


def get_billing(db_path: Union[str, Path] = DATABASE_PATH) -> pd.DataFrame:
    """Return all real billing records from the shared database."""
    return query_data("SELECT * FROM billing", db_path=db_path)


def validate_database() -> dict:
    """Load the real billing CSV and check the shared database."""
    loaded_rows = load_billing_data()
    tables = query_data(
        """
        SELECT table_name
        FROM information_schema.tables
        WHERE table_schema = 'main'
        """
    )["table_name"].tolist()
    required_tables = {"billing"}
    if not required_tables.issubset(set(tables)):
        raise RuntimeError("One or more required database tables were not created.")

    billing = get_billing()
    if billing.empty:
        raise RuntimeError("Billing records were not available after loading.")
    actual_total = float(billing["EffectiveCost"].sum())
    source = pd.read_csv(BILLING_CSV)
    expected_total = float(source["EffectiveCost"].sum())
    if not math.isclose(actual_total, expected_total, rel_tol=1e-12, abs_tol=0.01):
        raise RuntimeError("The total effective cost does not match the source CSV.")

    return {
        "tables": sorted(required_tables),
        "loaded_rows": loaded_rows,
        "billing_rows": len(billing),
        "total_effective_cost_usd": actual_total,
        "providers": int(billing["ProviderName"].nunique()),
        "resources": int(billing["ResourceId"].nunique()),
    }


if __name__ == "__main__":
    validation_results = validate_database()
    print("Database validation passed:")
    for check, result in validation_results.items():
        print("- {0}: {1}".format(check, result))
