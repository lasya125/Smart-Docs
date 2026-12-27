"""Focused tests for Milestone 1 business rules (run with python -m unittest)."""

import tempfile
import unittest
from datetime import date
from pathlib import Path

from business import (BusinessError, delete_supplier, extract_invoice_pdf, format_inr, invoice_status, recommend_suppliers,
                      record_order_payment, record_supplier_payment, save_invoice, save_product_requirement,
                      save_raw_material, save_supplier, save_supplier_quote, create_distributor_order,
                      save_distributor, set_business_setting, set_order_status, cancel_distributor_order,
                      save_budget, save_expense, save_inventory_quantity, get_large_order_alerts,
                      get_production_plan)
from database import clear_business_data, connect, initialize_database, reset_demo_data


class BusinessRuleTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.db = Path(self.temp_dir.name) / "test.sqlite3"
        initialize_database(self.db)
        self.supplier = save_supplier({"name": "Fictional Ingredients Co", "materials": "Botanical extract"}, db_path=self.db)
        self.invoice_data = {"supplier_id": self.supplier, "invoice_number": "TEST-100", "invoice_date": "2026-12-01", "due_date": "2026-12-31", "material": "Botanical extract", "quantity": 10, "unit_price": 12.5}

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_invoice_total_and_duplicate_protection(self):
        invoice_id = save_invoice(self.invoice_data, db_path=self.db)
        self.assertGreater(invoice_id, 0)
        with self.assertRaisesRegex(BusinessError, "Duplicate invoice"):
            save_invoice(self.invoice_data, db_path=self.db)

    def test_partial_and_full_payment_limits(self):
        invoice_id = save_invoice(self.invoice_data, db_path=self.db)
        record_supplier_payment(invoice_id, 50, "2026-12-10", db_path=self.db)
        with self.assertRaisesRegex(BusinessError, "exceeds"):
            record_supplier_payment(invoice_id, 100, "2026-12-11", db_path=self.db)
        record_supplier_payment(invoice_id, 75, "2026-12-12", db_path=self.db)
        self.assertEqual(invoice_status(125, 50, "2026-12-31", date(2026, 12, 15)), "Partially paid")
        self.assertEqual(invoice_status(125, 125, "2026-12-31", date(2026, 12, 15)), "Paid")

    def test_overdue_and_supplier_delete_guard(self):
        self.assertEqual(invoice_status(10, 0, "2026-12-01", date(2026, 12, 2)), "Overdue")
        save_invoice(self.invoice_data, db_path=self.db)
        with self.assertRaisesRegex(BusinessError, "has invoices"):
            delete_supplier(self.supplier, db_path=self.db)

    def test_supplier_name_required(self):
        with self.assertRaisesRegex(BusinessError, "required"):
            save_supplier({"name": "  "}, db_path=self.db)

    def test_procurement_score_considers_more_than_price(self):
        second = save_supplier({"name": "Fictional Supply Partners"}, db_path=self.db)
        material = save_raw_material("Botanical powder", "kg", 5, db_path=self.db)
        save_supplier_quote({"supplier_id":self.supplier,"material_id":material,"quoted_on":"2026-12-01","unit_price":10,"quote_quantity":100,"quality_rating":1,"delivery_days":15,"transport_cost":100}, db_path=self.db)
        save_supplier_quote({"supplier_id":second,"material_id":material,"quoted_on":"2026-12-01","unit_price":12,"quote_quantity":100,"quality_rating":5,"delivery_days":2,"transport_cost":0}, db_path=self.db)
        offers = recommend_suppliers(material, db_path=self.db)
        self.assertEqual(offers[0]["supplier"], "Fictional Supply Partners")
        self.assertEqual(offers[0]["score_explanation"], "Weighted: landed cost 40%, quality 30%, delivery speed 20%, transport cost 10%.")

    def test_order_advance_credit_and_configurable_cancellation(self):
        material = save_raw_material("Citrate", "kg", 2, db_path=self.db)
        save_supplier_quote({"supplier_id":self.supplier,"material_id":material,"quoted_on":"2026-12-01","unit_price":20,"quote_quantity":10,"quality_rating":5,"delivery_days":3,"transport_cost":0}, db_path=self.db)
        save_product_requirement("Fictional Blend", material, .5, db_path=self.db)
        distributor = save_distributor({"name":"Demo Retailer"}, db_path=self.db)
        order_id, total, advance = create_distributor_order(distributor, "ORD-TEST-1", "2026-10-01", [{"product_name":"Fictional Blend","quantity":10,"unit_price":50}], db_path=self.db)
        self.assertEqual(total, 500)
        self.assertEqual(advance, 100)
        record_order_payment(order_id, 100, "2026-10-01", "Advance", db_path=self.db)
        set_order_status(order_id, "Delivered", "2026-10-01", db_path=self.db)
        from database import connect
        with connect(self.db) as con:
            due = con.execute("SELECT credit_due_date FROM distributor_orders WHERE id=?", (order_id,)).fetchone()[0]
        self.assertEqual(due, "2026-11-30")
        set_business_setting("cancellation_refund_percent", 50, self.db)
        set_business_setting("cancellation_fee", 10, self.db)
        refund = cancel_distributor_order(order_id, self.db)
        self.assertEqual(refund, 40)
        record_order_payment(order_id, refund, "2026-12-02", "Refund", db_path=self.db)

    def test_expense_and_budget_period_reporting_records(self):
        save_expense("2026-12-05", "Packaging", "Fictional containers", 125, self.db)
        save_budget("Monthly", "2026-12", "Packaging", 100, db_path=self.db)
        from database import connect
        with connect(self.db) as con:
            actual = con.execute("SELECT SUM(amount) FROM expenses WHERE category='Packaging'").fetchone()[0]
            planned = con.execute("SELECT amount FROM budgets WHERE period_type='Monthly' AND period_key='2026-12' AND category='Packaging'").fetchone()[0]
        self.assertEqual(actual, 125)
        self.assertEqual(planned, 100)
        with self.assertRaisesRegex(BusinessError, "valid monthly"):
            save_budget("Monthly", "2026-13", "Packaging", 100, db_path=self.db)

    def test_pdf_extraction_returns_reviewable_invoice_suggestions(self):
        import pymupdf
        doc = pymupdf.open()
        page = doc.new_page()
        page.insert_text((72,72), "Invoice No: DEMO-77\n2026-12-05")
        result = extract_invoice_pdf(doc.tobytes())
        self.assertEqual(result["invoice_number"], "DEMO-77")
        self.assertEqual(result["invoice_date"], "2026-12-05")
        doc.close()

    def test_large_order_review_and_human_controlled_production_plan(self):
        material = save_raw_material("Demo tablet blend", "kg", 10, db_path=self.db)
        save_supplier_quote({"supplier_id":self.supplier,"material_id":material,"quoted_on":"2026-12-01","unit_price":100,"quote_quantity":50,"quality_rating":4.5,"delivery_days":5,"transport_cost":0}, db_path=self.db)
        save_product_requirement("Demo tablet pack", material, .5, db_path=self.db)
        save_inventory_quantity(material, 20, "2026-12-20", "Counted sample stock", self.db)
        distributor = save_distributor({"name":"Demo Production Buyer"}, db_path=self.db)
        order_id, total, advance = create_distributor_order(distributor, "SAMPLE-LARGE-1", "2026-12-20", [{"product_name":"Demo tablet pack","quantity":300,"unit_price":1000}], self.db)
        self.assertGreaterEqual(total, 250000)
        set_order_status(order_id, "Confirmed", db_path=self.db)
        alerts = get_large_order_alerts(self.db)
        self.assertEqual(alerts[0]["order_number"], "SAMPLE-LARGE-1")
        plan = get_production_plan(self.db)
        self.assertEqual(plan["orders"], [])
        self.assertEqual(plan["excluded_orders"][0]["order_number"], "SAMPLE-LARGE-1")
        record_order_payment(order_id, advance, "2026-12-21", "Advance", db_path=self.db)
        plan = get_production_plan(self.db)
        self.assertEqual(plan["orders"][0]["order_number"], "SAMPLE-LARGE-1")
        self.assertEqual(plan["materials"][0]["shortage"], 130)

    def test_demo_reset_uses_labeled_indian_supplement_examples(self):
        reset_demo_data(self.db)
        from database import connect
        with connect(self.db) as con:
            suppliers = [row[0] for row in con.execute("SELECT name FROM suppliers")]
            invoice_values = [row[0] for row in con.execute("SELECT total_amount FROM invoices")]
            order_values = [row[0] for row in con.execute("SELECT total_value FROM distributor_orders")]
            materials = [row[0] for row in con.execute("SELECT name FROM raw_materials")]
            table_counts = {table: con.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0] for table in [
                "supplier_payments", "invoices", "supplier_quotes", "product_material_requirements",
                "order_payments", "order_status_history", "distributor_order_items", "distributor_orders",
                "distributors", "expenses", "budgets", "material_inventory", "raw_materials", "suppliers",
            ]}
        self.assertTrue(all(name.startswith("SAMPLE ·") for name in suppliers))
        self.assertGreater(max(invoice_values), 10000)
        self.assertGreater(max(order_values), 250000)
        self.assertIn("Whey protein concentrate 80%", materials)
        self.assertIn("Zinc gluconate, food grade", materials)
        self.assertEqual(table_counts, {
            "supplier_payments":1, "invoices":3, "supplier_quotes":18, "product_material_requirements":26,
            "order_payments":1, "order_status_history":5, "distributor_order_items":3, "distributor_orders":3,
            "distributors":2, "expenses":5, "budgets":10, "material_inventory":14, "raw_materials":14, "suppliers":4,
        })

    def test_clear_business_data_verifies_every_table_and_reuses_no_demo_rows(self):
        reset_demo_data(self.db)
        cleared = clear_business_data(self.db)
        self.assertTrue(cleared)
        self.assertEqual(sum(cleared.values()), 0)
        initialize_database(self.db)
        with connect(self.db) as con:
            tables = [row[0] for row in con.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'")]
            counts = [con.execute(f'SELECT COUNT(*) FROM "{table}"').fetchone()[0] for table in tables]
        self.assertTrue(counts)
        self.assertTrue(all(count == 0 for count in counts))

    def test_currency_uses_indian_digit_grouping(self):
        self.assertEqual(format_inr(100000), "₹1,00,000.00")
        self.assertEqual(format_inr(1234567.8), "₹12,34,567.80")
        self.assertEqual(format_inr(0, 0), "₹0")


if __name__ == "__main__":
    unittest.main()
