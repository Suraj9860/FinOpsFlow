import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from common.cloud_bootstrap import ensure_warehouse, WarehouseStartupError


class CloudBootstrapTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.db = self.root / "database/finopsflow.duckdb"
        self.csv = self.root / "data/FinOpsFlow_Billing.csv"
        self.builder = self.root / "src/build_warehouse.py"

    def source(self):
        self.csv.parent.mkdir()
        self.csv.write_text("synthetic fixture")

    def script(self, text):
        self.builder.parent.mkdir()
        self.builder.write_text(text)

    def test_existing_database_preserved(self):
        self.db.parent.mkdir()
        self.db.write_bytes(b"local warehouse")
        self.assertEqual(ensure_warehouse(self.root), self.db)
        self.assertEqual(self.db.read_bytes(), b"local warehouse")

    def test_missing_csv(self):
        with self.assertRaisesRegex(WarehouseStartupError, "Missing data/"):
            ensure_warehouse(self.root)

    def test_missing_builder(self):
        self.source()
        with self.assertRaisesRegex(WarehouseStartupError, "Missing src/"):
            ensure_warehouse(self.root)

    def test_successful_bootstrap_and_repeat(self):
        self.source()
        self.script("from pathlib import Path\n"
                    "Path('database/finopsflow.duckdb').write_bytes(b'fixture')\n")
        with patch("common.cloud_bootstrap._validate_new_database") as verify:
            self.assertEqual(ensure_warehouse(self.root), self.db)
            self.assertEqual(ensure_warehouse(self.root), self.db)
            verify.assert_called_once_with(self.db)
        self.assertEqual(self.csv.read_text(), "synthetic fixture")

    def test_builder_failure_does_not_leave_partial_database(self):
        self.source()
        self.script("from pathlib import Path\n"
                    "Path('database/finopsflow.duckdb').write_bytes(b'partial')\n"
                    "raise SystemExit(1)\n")
        with self.assertRaises(WarehouseStartupError):
            ensure_warehouse(self.root)
        self.assertFalse(self.db.exists())

    def test_no_warehouse_created(self):
        self.source()
        self.script("pass\n")
        with self.assertRaises(WarehouseStartupError):
            ensure_warehouse(self.root)

    def test_validation_failure_removes_new_database(self):
        self.source()
        self.script("from pathlib import Path\n"
                    "Path('database/finopsflow.duckdb').write_bytes(b'bad')\n")
        with patch("common.cloud_bootstrap._validate_new_database", side_effect=ValueError):
            with self.assertRaises(WarehouseStartupError):
                ensure_warehouse(self.root)
        self.assertFalse(self.db.exists())

    def test_existing_empty_database_not_overwritten(self):
        self.db.parent.mkdir()
        self.db.touch()
        with self.assertRaisesRegex(WarehouseStartupError, "existing warehouse is empty"):
            ensure_warehouse(self.root)
        self.assertTrue(self.db.exists())
