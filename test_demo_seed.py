"""Tests for safe initialization of the fictional deployment dataset."""

import tempfile
import unittest
from pathlib import Path

from business import save_supplier
from database import clear_business_data, connect, initialize_database
from demo_seed import ensure_sample_data


class DemoSeedTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.db_path = Path(self.temp_dir.name) / "test.db"
        initialize_database(self.db_path)

    def tearDown(self):
        self.temp_dir.cleanup()

    def counts(self):
        with connect(self.db_path) as con:
            tables = [row[0] for row in con.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'")]
            return {table: int(con.execute(f'SELECT COUNT(*) FROM "{table}"').fetchone()[0]) for table in tables}

    def test_fresh_database_gets_complete_dataset_once(self):
        result = ensure_sample_data(self.db_path)
        self.assertEqual(result["status"], "initialized")
        counts = self.counts()
        self.assertEqual(counts["suppliers"], 9)
        self.assertEqual(counts["raw_materials"], 8)
        self.assertEqual(counts["invoices"], 5)
        self.assertEqual(counts["supplier_payments"], 2)
        self.assertEqual(counts["supplier_quotes"], 16)
        self.assertEqual(counts["distributors"], 5)
        self.assertEqual(counts["distributor_orders"], 6)
        self.assertEqual(counts["order_payments"], 6)
        self.assertEqual(counts["expenses"], 5)
        self.assertEqual(counts["budgets"], 10)
        self.assertEqual(ensure_sample_data(self.db_path)["status"], "already_initialized")
        self.assertEqual(self.counts(), counts)

    def test_reset_stays_empty_after_app_restarts(self):
        ensure_sample_data(self.db_path)
        cleared = clear_business_data(self.db_path)
        self.assertTrue(all(value == 0 for value in cleared.values()))
        self.assertEqual(ensure_sample_data(self.db_path)["status"], "already_initialized")
        self.assertTrue(all(value == 0 for value in self.counts().values()))

    def test_genuine_existing_records_are_never_mixed_with_demo_data(self):
        save_supplier({"name": "Existing Business Supplier", "notes": "Genuine business record."}, db_path=self.db_path)
        result = ensure_sample_data(self.db_path)
        self.assertEqual(result["status"], "skipped_genuine_records")
        counts = self.counts()
        self.assertEqual(counts["suppliers"], 1)
        self.assertEqual(counts["invoices"], 0)


if __name__ == "__main__":
    unittest.main()
