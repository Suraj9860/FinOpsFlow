"""FinOpsFlow cloud startup fix. Run beside app.py with Streamlit stopped."""
from pathlib import Path
import tempfile
import shutil

FILES = {'UPDATE_cloud_deployment.md': '# FinOpsFlow cloud deployment initialization (v0.4.4)\n'
                               '\n'
                               'The app now builds database/finopsflow.duckdb from the existing synthetic '
                               'billing source on first startup when the database does not exist. A '
                               'non-empty local warehouse is preserved. The process uses the existing '
                               'src/build_warehouse.py with the repository as its working directory and '
                               'validates the newly built billing table. Startup failures give a '
                               'cloud-friendly message; detailed output is available in the runtime logs.\n'
                               '\n'
                               'Deploy the feature/executive-cloud-cost branch with app.py as the entry '
                               'point. Ensure data/FinOpsFlow_Billing.csv, src/build_warehouse.py and '
                               'requirements.txt are tracked in the deployed branch. Do not publish private '
                               'billing data; this project uses synthetic development records. There is no '
                               'need to track the generated DuckDB database merely to deploy.\n'
                               '\n'
                               'Run python -m unittest discover -s tests before committing. Verify all six '
                               'dashboards in the cloud after pushing.\n',
 'common/cloud_bootstrap.py': '"""Initialize the read-only analytics warehouse on a fresh deployment."""\n'
                              'from pathlib import Path\n'
                              'import subprocess\n'
                              'import sys\n'
                              'import threading\n'
                              '\n'
                              '_LOCK = threading.Lock()\n'
                              '\n'
                              '\n'
                              'class WarehouseStartupError(RuntimeError):\n'
                              '    pass\n'
                              '\n'
                              '\n'
                              'def _validate_new_database(database):\n'
                              '    import duckdb\n'
                              '    with duckdb.connect(str(database), read_only=True) as connection:\n'
                              '        row = connection.execute(\n'
                              '            "SELECT ChargePeriodStart, BillingCurrency, ProviderName, "\n'
                              '            "ServiceName, RegionName, BusinessUnit, ResourceId, "\n'
                              '            "ChargeCategory, BilledCost, EffectiveCost FROM billing LIMIT 1"\n'
                              '        ).fetchone()\n'
                              '    if row is None:\n'
                              '        raise WarehouseStartupError("The generated warehouse contains no '
                              'billing rows.")\n'
                              '\n'
                              '\n'
                              'def ensure_warehouse(root):\n'
                              '    """Build only if absent; concurrent sessions wait for the same '
                              'initialization."""\n'
                              '    root = Path(root).resolve()\n'
                              '    database = root / "database/finopsflow.duckdb"\n'
                              '    source = root / "data/FinOpsFlow_Billing.csv"\n'
                              '    builder = root / "src/build_warehouse.py"\n'
                              '\n'
                              '    with _LOCK:\n'
                              '        if database.is_file():\n'
                              '            if database.stat().st_size:\n'
                              '                return database\n'
                              '            raise WarehouseStartupError(\n'
                              '                "The existing warehouse is empty. Inspect the build logs '
                              'before rebuilding."\n'
                              '            )\n'
                              '        if database.exists():\n'
                              '            raise WarehouseStartupError("The warehouse path is not a file.")\n'
                              '        if not source.is_file():\n'
                              '            raise WarehouseStartupError(\n'
                              '                "Missing data/FinOpsFlow_Billing.csv. Push the original '
                              'synthetic CSV "\n'
                              '                "to the deployed GitHub branch, then reboot the app."\n'
                              '            )\n'
                              '        if not builder.is_file():\n'
                              '            raise WarehouseStartupError(\n'
                              '                "Missing src/build_warehouse.py. Push the existing warehouse '
                              'builder."\n'
                              '            )\n'
                              '\n'
                              '        database.parent.mkdir(parents=True, exist_ok=True)\n'
                              '        wal = database.with_name(database.name + ".wal")\n'
                              '        if wal.exists():\n'
                              '            raise WarehouseStartupError("An existing warehouse recovery file '
                              'needs review.")\n'
                              '        try:\n'
                              '            result = subprocess.run(\n'
                              '                [sys.executable, str(builder)], cwd=str(root),\n'
                              '                capture_output=True, text=True, timeout=600, check=True\n'
                              '            )\n'
                              '            if result.stdout:\n'
                              '                print(result.stdout[-4000:], file=sys.stderr)\n'
                              '            if not database.is_file() or not database.stat().st_size:\n'
                              '                raise WarehouseStartupError("The script did not create the '
                              'expected warehouse.")\n'
                              '            _validate_new_database(database)\n'
                              '        except Exception as error:\n'
                              '            if isinstance(error, subprocess.CalledProcessError):\n'
                              '                print((error.stderr or error.stdout or "")[-6000:], '
                              'file=sys.stderr)\n'
                              '            else:\n'
                              '                print(f"Warehouse initialization error: {error}", '
                              'file=sys.stderr)\n'
                              '            # Was absent before this run; do not remove an existing local '
                              'warehouse.\n'
                              '            for artifact in (database, wal):\n'
                              '                if artifact.is_file():\n'
                              '                    try:\n'
                              '                        artifact.unlink()\n'
                              '                    except OSError as cleanup_error:\n'
                              '                        print(f"Warehouse cleanup error: {cleanup_error}", '
                              'file=sys.stderr)\n'
                              '            raise WarehouseStartupError(\n'
                              '                "Warehouse initialization failed. Open Manage app and inspect '
                              'the build logs."\n'
                              '            ) from error\n'
                              '        return database\n',
 'tests/test_cloud_bootstrap.py': 'import tempfile\n'
                                  'import unittest\n'
                                  'from pathlib import Path\n'
                                  'from unittest.mock import patch\n'
                                  'from common.cloud_bootstrap import ensure_warehouse, '
                                  'WarehouseStartupError\n'
                                  '\n'
                                  '\n'
                                  'class CloudBootstrapTests(unittest.TestCase):\n'
                                  '    def setUp(self):\n'
                                  '        self.temp = tempfile.TemporaryDirectory()\n'
                                  '        self.addCleanup(self.temp.cleanup)\n'
                                  '        self.root = Path(self.temp.name)\n'
                                  '        self.db = self.root / "database/finopsflow.duckdb"\n'
                                  '        self.csv = self.root / "data/FinOpsFlow_Billing.csv"\n'
                                  '        self.builder = self.root / "src/build_warehouse.py"\n'
                                  '\n'
                                  '    def source(self):\n'
                                  '        self.csv.parent.mkdir()\n'
                                  '        self.csv.write_text("synthetic fixture")\n'
                                  '\n'
                                  '    def script(self, text):\n'
                                  '        self.builder.parent.mkdir()\n'
                                  '        self.builder.write_text(text)\n'
                                  '\n'
                                  '    def test_existing_database_preserved(self):\n'
                                  '        self.db.parent.mkdir()\n'
                                  '        self.db.write_bytes(b"local warehouse")\n'
                                  '        self.assertEqual(ensure_warehouse(self.root), self.db)\n'
                                  '        self.assertEqual(self.db.read_bytes(), b"local warehouse")\n'
                                  '\n'
                                  '    def test_missing_csv(self):\n'
                                  '        with self.assertRaisesRegex(WarehouseStartupError, "Missing '
                                  'data/"):\n'
                                  '            ensure_warehouse(self.root)\n'
                                  '\n'
                                  '    def test_missing_builder(self):\n'
                                  '        self.source()\n'
                                  '        with self.assertRaisesRegex(WarehouseStartupError, "Missing '
                                  'src/"):\n'
                                  '            ensure_warehouse(self.root)\n'
                                  '\n'
                                  '    def test_successful_bootstrap_and_repeat(self):\n'
                                  '        self.source()\n'
                                  '        self.script("from pathlib import Path\\n"\n'
                                  '                    '
                                  '"Path(\'database/finopsflow.duckdb\').write_bytes(b\'fixture\')\\n")\n'
                                  '        with patch("common.cloud_bootstrap._validate_new_database") as '
                                  'verify:\n'
                                  '            self.assertEqual(ensure_warehouse(self.root), self.db)\n'
                                  '            self.assertEqual(ensure_warehouse(self.root), self.db)\n'
                                  '            verify.assert_called_once_with(self.db)\n'
                                  '        self.assertEqual(self.csv.read_text(), "synthetic fixture")\n'
                                  '\n'
                                  '    def test_builder_failure_does_not_leave_partial_database(self):\n'
                                  '        self.source()\n'
                                  '        self.script("from pathlib import Path\\n"\n'
                                  '                    '
                                  '"Path(\'database/finopsflow.duckdb\').write_bytes(b\'partial\')\\n"\n'
                                  '                    "raise SystemExit(1)\\n")\n'
                                  '        with self.assertRaises(WarehouseStartupError):\n'
                                  '            ensure_warehouse(self.root)\n'
                                  '        self.assertFalse(self.db.exists())\n'
                                  '\n'
                                  '    def test_no_warehouse_created(self):\n'
                                  '        self.source()\n'
                                  '        self.script("pass\\n")\n'
                                  '        with self.assertRaises(WarehouseStartupError):\n'
                                  '            ensure_warehouse(self.root)\n'
                                  '\n'
                                  '    def test_validation_failure_removes_new_database(self):\n'
                                  '        self.source()\n'
                                  '        self.script("from pathlib import Path\\n"\n'
                                  '                    '
                                  '"Path(\'database/finopsflow.duckdb\').write_bytes(b\'bad\')\\n")\n'
                                  '        with patch("common.cloud_bootstrap._validate_new_database", '
                                  'side_effect=ValueError):\n'
                                  '            with self.assertRaises(WarehouseStartupError):\n'
                                  '                ensure_warehouse(self.root)\n'
                                  '        self.assertFalse(self.db.exists())\n'
                                  '\n'
                                  '    def test_existing_empty_database_not_overwritten(self):\n'
                                  '        self.db.parent.mkdir()\n'
                                  '        self.db.touch()\n'
                                  '        with self.assertRaisesRegex(WarehouseStartupError, "existing '
                                  'warehouse is empty"):\n'
                                  '            ensure_warehouse(self.root)\n'
                                  '        self.assertTrue(self.db.exists())\n'}

def install(root):
    app = root/"app.py"
    builder = root/"src/build_warehouse.py"
    source = root/"data/FinOpsFlow_Billing.csv"
    if not all(p.is_file() for p in [app, builder, source, root/"common/sql_analytics.py"]):
        raise SystemExit("Run in FinOpsFlow root; app.py, source CSV, and warehouse builder must be present.")
    old = app.read_text(encoding="utf-8")
    if "ensure_warehouse(" in old:
        raise SystemExit("Warehouse initialization is already present.")
    if "FinOpsFlow v0.4.4" not in old:
        raise SystemExit("Expected FinOpsFlow v0.4.4; no changes made.")
    marker = "pages = ["
    if old.count(marker) != 1:
        raise SystemExit("Unexpected app.py structure; no changes made.")
    startup = """from common.cloud_bootstrap import ensure_warehouse, WarehouseStartupError

try:
    with st.spinner("Preparing billing warehouse..."):
        ensure_warehouse(Path(__file__).resolve().parent)
except WarehouseStartupError as error:
    st.error(str(error))
    st.stop()

"""
    files = dict(FILES)
    files["app.py"] = old.replace(marker, startup + marker, 1)
    for name,body in files.items():
        if name != "app.py" and (root/name).exists():
            raise SystemExit("File already exists: "+name+"; no changes made.")
        if name.endswith(".py"):
            compile(body,name,"exec")
    print("This adds automatic warehouse initialization. Existing CSV, database, version, and six dashboards remain unchanged.")
    if input("Type YES to apply cloud fix: ").strip().upper() != "YES":
        raise SystemExit("Cancelled.")
    backup = Path(tempfile.mkdtemp(prefix="FinOpsCloud_backup_"))
    shutil.copy2(app,backup/"app.py")
    written = []
    try:
        for name,body in files.items():
            target=root/name
            target.parent.mkdir(parents=True,exist_ok=True)
            written.append(name)
            target.write_text(body,encoding="utf-8")
            print("Updated:",name)
    except Exception:
        for name in written:
            target=root/name
            if name=="app.py":
                shutil.copy2(backup/"app.py",target)
            elif target.exists():
                target.unlink()
        raise
    print("Backup:",backup)
    print("Cloud initialization fix installed.")
    print("Next: python -m unittest discover -s tests")

if __name__ == "__main__":
    install(Path(__file__).resolve().parent)
