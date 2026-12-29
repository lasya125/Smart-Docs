"""Safe, restart-proof initialization of the fictional Minvit demo dataset."""

from __future__ import annotations

import json
from pathlib import Path
from threading import Lock

from business import (
    cancel_distributor_order,
    create_distributor_order,
    record_order_payment,
    record_supplier_payment,
    save_budget,
    save_distributor,
    save_expense,
    save_inventory_quantity,
    save_invoice,
    save_product_requirement,
    save_raw_material,
    save_supplier,
    save_supplier_quote,
    set_order_status,
    verify_order_advance,
)
from database import DB_PATH, connect

DATA_PATH = Path(__file__).with_name("sample_data.json")
SEED_VERSION = 1
_SEED_LOCK = Lock()


def _ids(db_path: str | Path, table: str) -> dict[str, int]:
    with connect(db_path) as con:
        return {row["name"]: int(row["id"]) for row in con.execute(f'SELECT id,name FROM "{table}"')}


def _count(con, table: str) -> int:
    return int(con.execute(f'SELECT COUNT(*) FROM "{table}"').fetchone()[0])


def _contains_only_demo_records(con) -> bool:
    """Avoid adding the sample set to a database that contains genuine records."""
    checks = [
        ("suppliers", "SELECT COUNT(*) FROM suppliers WHERE lower(notes) NOT LIKE '%demonstration sample supplier%'"),
        ("raw_materials", "SELECT COUNT(*) FROM raw_materials WHERE is_demo=0"),
        ("invoices", "SELECT COUNT(*) FROM invoices WHERE is_demo=0"),
        ("distributors", "SELECT COUNT(*) FROM distributors WHERE is_demo=0"),
        ("expenses", "SELECT COUNT(*) FROM expenses WHERE is_demo=0"),
        ("supplier_quotes", "SELECT COUNT(*) FROM supplier_quotes WHERE lower(notes) NOT LIKE 'fictional demonstration quote%'"),
        ("product_material_requirements", "SELECT COUNT(*) FROM product_material_requirements WHERE product_name NOT LIKE 'DEMO ·%'"),
        ("material_inventory", "SELECT COUNT(*) FROM material_inventory WHERE lower(notes) NOT LIKE 'fictional demonstration physical-stock snapshot%'"),
        ("budgets", "SELECT COUNT(*) FROM budgets WHERE lower(notes) NOT LIKE 'fictional demonstration budget%'"),
        ("distributor_orders", "SELECT COUNT(*) FROM distributor_orders WHERE order_number NOT LIKE 'DEMO-ORD-%'"),
        ("distributor_order_items", "SELECT COUNT(*) FROM distributor_order_items i JOIN distributor_orders o ON o.id=i.order_id WHERE o.order_number NOT LIKE 'DEMO-ORD-%'"),
        ("supplier_payments", "SELECT COUNT(*) FROM supplier_payments WHERE lower(notes) NOT LIKE '%demonstration sample payment%'"),
        ("order_payments", "SELECT COUNT(*) FROM order_payments WHERE reference NOT LIKE 'DEMO-PAY-%'"),
        ("order_status_history", "SELECT COUNT(*) FROM order_status_history h JOIN distributor_orders o ON o.id=h.order_id WHERE o.order_number NOT LIKE 'DEMO-ORD-%'"),
        ("invoice_verifications", "SELECT COUNT(*) FROM invoice_verifications v JOIN invoices i ON i.id=v.invoice_id WHERE i.is_demo=0"),
    ]
    for table, sql in checks:
        if _count(con, table) and int(con.execute(sql).fetchone()[0]):
            return False
    return True


def ensure_sample_data(db_path: str | Path = DB_PATH) -> dict:
    """Seed missing fictional records once, without replacing existing records.

    A small file marker is deliberately outside SQLite: the app's Clear all
    action can still leave every database table empty and will not auto-reseed
    the data on its rerun. If the marker is absent, only an empty or entirely
    demo-labelled database is eligible for additive completion.
    """
    db_path = Path(db_path)
    marker = db_path.with_name(f".minvit_demo_seed_v{SEED_VERSION}.complete")
    with _SEED_LOCK:
        if marker.exists():
            return {"status": "already_initialized", "added": {}}

        with connect(db_path) as con:
            if not _contains_only_demo_records(con):
                return {"status": "skipped_genuine_records", "added": {}}

        data = json.loads(DATA_PATH.read_text(encoding="utf-8"))
        added = {
            "suppliers": 0, "raw_materials": 0, "invoices": 0,
            "supplier_payments": 0, "supplier_quotes": 0,
            "product_material_requirements": 0, "inventory": 0,
            "distributors": 0, "expenses": 0, "budgets": 0,
            "orders": 0, "order_payments": 0,
        }

        supplier_ids = _ids(db_path, "suppliers")
        for row in data["suppliers"]:
            if row["name"] not in supplier_ids:
                save_supplier(row, db_path=db_path)
                added["suppliers"] += 1
        supplier_ids = _ids(db_path, "suppliers")

        material_ids = _ids(db_path, "raw_materials")
        for row in data["raw_materials"]:
            if row["name"] not in material_ids:
                save_raw_material(row["name"], row["unit"], row["reorder_level"], row["notes"], db_path=db_path, is_demo=True)
                added["raw_materials"] += 1
        material_ids = _ids(db_path, "raw_materials")

        invoice_ids = {}
        for row in data["invoices"]:
            with connect(db_path) as con:
                existing = con.execute("SELECT id FROM invoices WHERE supplier_id=? AND invoice_number=?", (supplier_ids[row["supplier"]], row["invoice_number"])).fetchone()
            if existing:
                invoice_ids[row["invoice_number"]] = int(existing["id"])
                continue
            invoice_id = save_invoice({
                "supplier_id": supplier_ids[row["supplier"]],
                "invoice_number": row["invoice_number"],
                "invoice_date": row["invoice_date"],
                "due_date": row["due_date"],
                "material": row["material"],
                "quantity": row["quantity"],
                "unit_price": row["unit_price_inr"],
                "is_demo": True,
            }, db_path=db_path)
            invoice_ids[row["invoice_number"]] = invoice_id
            added["invoices"] += 1

        for row in data["supplier_payments"]:
            invoice_id = invoice_ids[row["invoice_number"]]
            with connect(db_path) as con:
                exists = con.execute("SELECT 1 FROM supplier_payments WHERE reference=?", (row["reference"],)).fetchone()
            if not exists:
                record_supplier_payment(invoice_id, row["amount_inr"], row["payment_date"], row["method"], row["reference"], row["notes"], db_path=db_path)
                added["supplier_payments"] += 1

        for row in data["supplier_quotes"]:
            supplier_id, material_id = supplier_ids[row["supplier"]], material_ids[row["material"]]
            with connect(db_path) as con:
                exists = con.execute("SELECT 1 FROM supplier_quotes WHERE supplier_id=? AND material_id=? AND quoted_on=?", (supplier_id, material_id, row["quoted_on"])).fetchone()
            if not exists:
                save_supplier_quote({
                    "supplier_id": supplier_id, "material_id": material_id,
                    "quoted_on": row["quoted_on"], "unit_price": row["unit_price_inr"],
                    "quote_quantity": row["quote_quantity"], "discount_percent": row["discount_percent"],
                    "quality_rating": row["quality_rating"], "delivery_days": row["delivery_days"],
                    "transport_cost": row["transport_cost_inr"],
                    "notes": "Fictional demonstration quote; validate specifications and current terms before purchasing.",
                }, db_path=db_path)
                added["supplier_quotes"] += 1

        for row in data["product_material_requirements"]:
            with connect(db_path) as con:
                exists = con.execute("SELECT 1 FROM product_material_requirements WHERE product_name=? COLLATE NOCASE AND material_id=?", (row["product_name"], material_ids[row["material"]])).fetchone()
            if not exists:
                save_product_requirement(row["product_name"], material_ids[row["material"]], row["quantity_per_unit"], db_path=db_path)
                added["product_material_requirements"] += 1

        for row in data["inventory"]:
            with connect(db_path) as con:
                exists = con.execute("SELECT 1 FROM material_inventory WHERE material_id=?", (material_ids[row["material"]],)).fetchone()
            if not exists:
                save_inventory_quantity(material_ids[row["material"]], row["quantity_on_hand"], row["updated_on"], "Fictional demonstration physical-stock snapshot.", db_path=db_path)
                added["inventory"] += 1

        distributor_ids = _ids(db_path, "distributors")
        for row in data["distributors"]:
            if row["name"] not in distributor_ids:
                save_distributor({**row, "is_demo": True}, db_path=db_path)
                added["distributors"] += 1
        distributor_ids = _ids(db_path, "distributors")

        for row in data["expenses"]:
            with connect(db_path) as con:
                exists = con.execute("SELECT 1 FROM expenses WHERE expense_date=? AND category=? AND description=?", (row["expense_date"], row["category"], row["description"])).fetchone()
            if not exists:
                save_expense(row["expense_date"], row["category"], row["description"], row["amount_inr"], db_path=db_path, is_demo=True)
                added["expenses"] += 1

        for row in data["budgets"]:
            with connect(db_path) as con:
                exists = con.execute("SELECT 1 FROM budgets WHERE period_type=? AND period_key=? AND category=?", (row["period_type"], row["period_key"], row["category"])).fetchone()
            if not exists:
                save_budget(row["period_type"], row["period_key"], row["category"], row["amount_inr"], "Fictional demonstration budget.", db_path=db_path)
                added["budgets"] += 1

        with connect(db_path) as con:
            for key, value in data["business_settings"].items():
                con.execute("INSERT OR IGNORE INTO business_settings(setting_key,setting_value) VALUES(?,?)", (key, str(float(value))))

        order_ids = {}
        for row in data["distributor_orders"]:
            with connect(db_path) as con:
                existing = con.execute("SELECT id,status FROM distributor_orders WHERE order_number=?", (row["order_number"],)).fetchone()
            if existing:
                order_id = int(existing["id"])
            else:
                order_id, _, _ = create_distributor_order(
                    distributor_ids[row["distributor"]], row["order_number"], row["order_date"],
                    [{"product_name": row["product"], "quantity": row["quantity"], "unit_price": row["unit_price_inr"]}],
                    db_path=db_path,
                )
                added["orders"] += 1
            order_ids[row["order_number"]] = order_id

            # Insert the demonstration payments before applying their requested
            # statuses. The business layer remains the sole authority for the
            # payment-first gate; underfunded sample orders stay Pending.
            for payment in row["payments"]:
                with connect(db_path) as con:
                    exists = con.execute("SELECT 1 FROM order_payments WHERE reference=?", (payment["reference"],)).fetchone()
                    order = con.execute("SELECT estimated_material_cost FROM distributor_orders WHERE id=?", (order_id,)).fetchone()
                if exists:
                    continue
                amount = float(order["estimated_material_cost"]) if payment["amount_inr"] == "advance_required" else float(payment["amount_inr"])
                payment_id = record_order_payment(
                    order_id, amount, payment["date"], payment["type"],
                    reference=payment["reference"], db_path=db_path,
                )
                with connect(db_path) as con:
                    con.execute("UPDATE order_payments SET notes=? WHERE id=?", ("Fictional demonstration payment.", payment_id))
                added["order_payments"] += 1

            if "Cancelled" in row["status_flow"]:
                with connect(db_path) as con:
                    status = con.execute("SELECT status FROM distributor_orders WHERE id=?", (order_id,)).fetchone()["status"]
                if status != "Cancelled":
                    cancel_distributor_order(order_id, db_path=db_path, reason=row["cancel_reason"])
            else:
                with connect(db_path) as con:
                    order = con.execute("""SELECT o.status,o.estimated_material_cost,o.advance_verified,
                        COALESCE(SUM(CASE WHEN p.payment_type='Refund' THEN -p.amount ELSE p.amount END),0) AS received
                        FROM distributor_orders o LEFT JOIN order_payments p ON p.order_id=o.id
                        WHERE o.id=? GROUP BY o.id""", (order_id,)).fetchone()
                fully_funded = float(order["received"]) + .005 >= float(order["estimated_material_cost"])
                if not fully_funded:
                    if order["status"] in {"Confirmed", "In Production", "Delivered"}:
                        set_order_status(order_id, "Pending", db_path=db_path)
                    continue
                if not order["advance_verified"]:
                    verify_order_advance(order_id, db_path=db_path)
                rank = {"Pending": 0, "Confirmed": 1, "In Production": 2, "Delivered": 3}
                for status in row["status_flow"]:
                    with connect(db_path) as con:
                        current = con.execute("SELECT status FROM distributor_orders WHERE id=?", (order_id,)).fetchone()["status"]
                    if current != "Cancelled" and rank.get(current, -1) < rank[status]:
                        event_date = row.get("delivered_date") if status == "Delivered" else None
                        set_order_status(order_id, status, event_date, db_path)

        marker.write_text(f"Minvit Pharma sample data version {SEED_VERSION}\n", encoding="utf-8")
        return {"status": "initialized", "added": added}
