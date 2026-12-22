"""Initialize the read-only analytics warehouse on a fresh deployment."""
from pathlib import Path
import subprocess
import sys
import threading

_LOCK = threading.Lock()


class WarehouseStartupError(RuntimeError):
    pass


def _validate_new_database(database):
    import duckdb
    with duckdb.connect(str(database), read_only=True) as connection:
        row = connection.execute(
            "SELECT ChargePeriodStart, BillingCurrency, ProviderName, "
            "ServiceName, RegionName, BusinessUnit, ResourceId, "
            "ChargeCategory, BilledCost, EffectiveCost FROM billing LIMIT 1"
        ).fetchone()
    if row is None:
        raise WarehouseStartupError("The generated warehouse contains no billing rows.")


def ensure_warehouse(root):
    """Build only if absent; concurrent sessions wait for the same initialization."""
    root = Path(root).resolve()
    database = root / "database/finopsflow.duckdb"
    source = root / "data/FinOpsFlow_Billing.csv"
    builder = root / "src/build_warehouse.py"

    with _LOCK:
        if database.is_file():
            if database.stat().st_size:
                return database
            raise WarehouseStartupError(
                "The existing warehouse is empty. Inspect the build logs before rebuilding."
            )
        if database.exists():
            raise WarehouseStartupError("The warehouse path is not a file.")
        if not source.is_file():
            raise WarehouseStartupError(
                "Missing data/FinOpsFlow_Billing.csv. Push the original synthetic CSV "
                "to the deployed GitHub branch, then reboot the app."
            )
        if not builder.is_file():
            raise WarehouseStartupError(
                "Missing src/build_warehouse.py. Push the existing warehouse builder."
            )

        database.parent.mkdir(parents=True, exist_ok=True)
        wal = database.with_name(database.name + ".wal")
        if wal.exists():
            raise WarehouseStartupError("An existing warehouse recovery file needs review.")
        try:
            result = subprocess.run(
                [sys.executable, str(builder)], cwd=str(root),
                capture_output=True, text=True, timeout=600, check=True
            )
            if result.stdout:
                print(result.stdout[-4000:], file=sys.stderr)
            if not database.is_file() or not database.stat().st_size:
                raise WarehouseStartupError("The script did not create the expected warehouse.")
            _validate_new_database(database)
        except Exception as error:
            if isinstance(error, subprocess.CalledProcessError):
                print((error.stderr or error.stdout or "")[-6000:], file=sys.stderr)
            else:
                print(f"Warehouse initialization error: {error}", file=sys.stderr)
            # Was absent before this run; do not remove an existing local warehouse.
            for artifact in (database, wal):
                if artifact.is_file():
                    try:
                        artifact.unlink()
                    except OSError as cleanup_error:
                        print(f"Warehouse cleanup error: {cleanup_error}", file=sys.stderr)
            raise WarehouseStartupError(
                "Warehouse initialization failed. Open Manage app and inspect the build logs."
            ) from error
        return database
