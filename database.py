"""SQLite setup and small data access helpers for the business system."""

from __future__ import annotations

import sqlite3
from pathlib import Path

DB_PATH = Path(__file__).with_name("business.db")


class ClosingConnection(sqlite3.Connection):
    """Close connections after a with block as well as committing/rolling back."""

    def __exit__(self, exc_type, exc_value, traceback):
        try:
            return super().__exit__(exc_type, exc_value, traceback)
        finally:
            self.close()


def connect(db_path: str | Path = DB_PATH) -> sqlite3.Connection:
    connection = sqlite3.connect(db_path, factory=ClosingConnection)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    return connection


def initialize_database(db_path: str | Path = DB_PATH) -> None:
    """Create the shared schema. Safe to run whenever the app starts."""
    with connect(db_path) as con:
        con.executescript("""
        CREATE TABLE IF NOT EXISTS suppliers (
            id INTEGER PRIMARY KEY,
            name TEXT NOT NULL COLLATE NOCASE UNIQUE,
            contact_person TEXT NOT NULL DEFAULT '',
            email TEXT NOT NULL DEFAULT '',
            phone TEXT NOT NULL DEFAULT '',
            address TEXT NOT NULL DEFAULT '',
            materials TEXT NOT NULL DEFAULT '',
            notes TEXT NOT NULL DEFAULT '',
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        );
        CREATE TABLE IF NOT EXISTS invoices (
            id INTEGER PRIMARY KEY,
            supplier_id INTEGER NOT NULL REFERENCES suppliers(id) ON DELETE RESTRICT,
            invoice_number TEXT NOT NULL COLLATE NOCASE,
            invoice_date TEXT NOT NULL,
            due_date TEXT,
            material TEXT NOT NULL,
            quantity REAL NOT NULL CHECK(quantity > 0),
            unit_price REAL NOT NULL CHECK(unit_price >= 0),
            total_amount REAL NOT NULL CHECK(total_amount >= 0),
            pdf_filename TEXT NOT NULL DEFAULT '',
            is_demo INTEGER NOT NULL DEFAULT 0 CHECK(is_demo IN (0,1)),
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            UNIQUE(supplier_id, invoice_number)
        );
        CREATE TABLE IF NOT EXISTS supplier_payments (
            id INTEGER PRIMARY KEY,
            invoice_id INTEGER NOT NULL REFERENCES invoices(id) ON DELETE RESTRICT,
            payment_date TEXT NOT NULL,
            amount REAL NOT NULL CHECK(amount > 0),
            method TEXT NOT NULL DEFAULT 'Bank transfer',
            reference TEXT NOT NULL DEFAULT '',
            notes TEXT NOT NULL DEFAULT '',
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        );
        CREATE TABLE IF NOT EXISTS raw_materials (
            id INTEGER PRIMARY KEY,
            name TEXT NOT NULL COLLATE NOCASE UNIQUE,
            unit TEXT NOT NULL DEFAULT 'kg',
            reorder_level REAL NOT NULL DEFAULT 0 CHECK(reorder_level >= 0),
            notes TEXT NOT NULL DEFAULT '',
            is_demo INTEGER NOT NULL DEFAULT 0 CHECK(is_demo IN (0,1)),
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        );
        CREATE TABLE IF NOT EXISTS material_inventory (
            material_id INTEGER PRIMARY KEY REFERENCES raw_materials(id) ON DELETE CASCADE,
            quantity_on_hand REAL NOT NULL DEFAULT 0 CHECK(quantity_on_hand >= 0),
            updated_on TEXT NOT NULL DEFAULT CURRENT_DATE,
            notes TEXT NOT NULL DEFAULT ''
        );
        CREATE TABLE IF NOT EXISTS inventory_batches (
            id INTEGER PRIMARY KEY,
            material_id INTEGER NOT NULL REFERENCES raw_materials(id) ON DELETE CASCADE,
            batch_number TEXT NOT NULL,
            quantity REAL NOT NULL CHECK(quantity > 0),
            expiry_date TEXT,
            received_date TEXT NOT NULL DEFAULT CURRENT_DATE,
            notes TEXT NOT NULL DEFAULT '',
            UNIQUE(material_id,batch_number)
        );
        CREATE TABLE IF NOT EXISTS supplier_quotes (
            id INTEGER PRIMARY KEY,
            supplier_id INTEGER NOT NULL REFERENCES suppliers(id) ON DELETE RESTRICT,
            material_id INTEGER NOT NULL REFERENCES raw_materials(id) ON DELETE CASCADE,
            quoted_on TEXT NOT NULL,
            unit_price REAL NOT NULL CHECK(unit_price >= 0),
            quote_quantity REAL NOT NULL CHECK(quote_quantity > 0),
            discount_percent REAL NOT NULL DEFAULT 0 CHECK(discount_percent BETWEEN 0 AND 100),
            quality_rating REAL NOT NULL DEFAULT 3 CHECK(quality_rating BETWEEN 1 AND 5),
            delivery_days INTEGER NOT NULL DEFAULT 7 CHECK(delivery_days >= 0),
            transport_cost REAL NOT NULL DEFAULT 0 CHECK(transport_cost >= 0),
            notes TEXT NOT NULL DEFAULT '',
            is_approved INTEGER NOT NULL DEFAULT 0 CHECK(is_approved IN (0,1)),
            minimum_order_quantity REAL NOT NULL DEFAULT 0 CHECK(minimum_order_quantity >= 0),
            payment_terms TEXT NOT NULL DEFAULT ''
        );
        CREATE TABLE IF NOT EXISTS invoice_verifications (
            id INTEGER PRIMARY KEY,
            invoice_id INTEGER NOT NULL REFERENCES invoices(id) ON DELETE RESTRICT,
            supplier_quote_id INTEGER NOT NULL REFERENCES supplier_quotes(id) ON DELETE RESTRICT,
            compared_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            invoice_quantity REAL NOT NULL,
            reference_quantity REAL NOT NULL,
            quantity_difference REAL NOT NULL,
            invoice_unit_price REAL NOT NULL,
            reference_unit_price REAL NOT NULL,
            unit_price_difference REAL NOT NULL,
            invoice_total REAL NOT NULL,
            reference_total REAL NOT NULL,
            potential_extra_amount REAL NOT NULL CHECK(potential_extra_amount >= 0),
            status TEXT NOT NULL CHECK(status IN ('Needs review','No discrepancy','Resolved')),
            resolution_note TEXT NOT NULL DEFAULT '',
            resolved_at TEXT
        );
        CREATE TABLE IF NOT EXISTS product_material_requirements (
            id INTEGER PRIMARY KEY,
            product_name TEXT NOT NULL COLLATE NOCASE,
            material_id INTEGER NOT NULL REFERENCES raw_materials(id) ON DELETE RESTRICT,
            quantity_per_unit REAL NOT NULL CHECK(quantity_per_unit > 0),
            UNIQUE(product_name, material_id)
        );
        CREATE TABLE IF NOT EXISTS distributors (
            id INTEGER PRIMARY KEY,
            name TEXT NOT NULL COLLATE NOCASE UNIQUE,
            contact_person TEXT NOT NULL DEFAULT '',
            email TEXT NOT NULL DEFAULT '',
            phone TEXT NOT NULL DEFAULT '',
            address TEXT NOT NULL DEFAULT '',
            notes TEXT NOT NULL DEFAULT '',
            is_demo INTEGER NOT NULL DEFAULT 0 CHECK(is_demo IN (0,1)),
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        );
        CREATE TABLE IF NOT EXISTS distributor_orders (
            id INTEGER PRIMARY KEY,
            distributor_id INTEGER NOT NULL REFERENCES distributors(id) ON DELETE RESTRICT,
            order_number TEXT NOT NULL UNIQUE,
            order_date TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'Pending' CHECK(status IN ('Pending','Confirmed','In Production','Delivered','Cancelled')),
            delivered_date TEXT,
            credit_due_date TEXT,
            total_value REAL NOT NULL CHECK(total_value >= 0),
            estimated_material_cost REAL NOT NULL DEFAULT 0 CHECK(estimated_material_cost >= 0),
            advance_required REAL NOT NULL DEFAULT 0 CHECK(advance_required >= 0),
            advance_verified INTEGER NOT NULL DEFAULT 0 CHECK(advance_verified IN (0,1)),
            cancellation_refund_due REAL NOT NULL DEFAULT 0 CHECK(cancellation_refund_due >= 0),
            cancellation_fee REAL NOT NULL DEFAULT 0 CHECK(cancellation_fee >= 0),
            cancellation_material_cost REAL NOT NULL DEFAULT 0 CHECK(cancellation_material_cost >= 0),
            cancellation_adjustment_amount REAL NOT NULL DEFAULT 0 CHECK(cancellation_adjustment_amount >= 0),
            cancellation_refund_percent REAL NOT NULL DEFAULT 100 CHECK(cancellation_refund_percent BETWEEN 0 AND 100),
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        );
        CREATE TABLE IF NOT EXISTS distributor_order_items (
            id INTEGER PRIMARY KEY,
            order_id INTEGER NOT NULL REFERENCES distributor_orders(id) ON DELETE CASCADE,
            product_name TEXT NOT NULL,
            quantity REAL NOT NULL CHECK(quantity > 0),
            unit_price REAL NOT NULL CHECK(unit_price >= 0),
            estimated_material_cost REAL NOT NULL DEFAULT 0 CHECK(estimated_material_cost >= 0)
        );
        CREATE TABLE IF NOT EXISTS order_material_tracking (
            id INTEGER PRIMARY KEY,
            order_id INTEGER NOT NULL REFERENCES distributor_orders(id) ON DELETE CASCADE,
            material_id INTEGER NOT NULL REFERENCES raw_materials(id) ON DELETE RESTRICT,
            purchased_quantity REAL NOT NULL DEFAULT 0 CHECK(purchased_quantity >= 0),
            allocated_quantity REAL NOT NULL DEFAULT 0 CHECK(allocated_quantity >= 0),
            purchased_cost REAL NOT NULL DEFAULT 0 CHECK(purchased_cost >= 0),
            notes TEXT NOT NULL DEFAULT '',
            UNIQUE(order_id,material_id)
        );
        CREATE TABLE IF NOT EXISTS order_payments (
            id INTEGER PRIMARY KEY,
            order_id INTEGER NOT NULL REFERENCES distributor_orders(id) ON DELETE RESTRICT,
            payment_date TEXT NOT NULL,
            payment_type TEXT NOT NULL CHECK(payment_type IN ('Advance','Settlement','Refund')),
            amount REAL NOT NULL CHECK(amount > 0),
            method TEXT NOT NULL DEFAULT 'Bank transfer',
            reference TEXT NOT NULL DEFAULT '',
            notes TEXT NOT NULL DEFAULT '',
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        );
        CREATE TABLE IF NOT EXISTS order_status_history (
            id INTEGER PRIMARY KEY,
            order_id INTEGER NOT NULL REFERENCES distributor_orders(id) ON DELETE CASCADE,
            from_status TEXT,
            to_status TEXT NOT NULL,
            changed_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            note TEXT NOT NULL DEFAULT ''
        );
        CREATE TABLE IF NOT EXISTS business_settings (
            setting_key TEXT PRIMARY KEY,
            setting_value TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS expenses (
            id INTEGER PRIMARY KEY,
            expense_date TEXT NOT NULL,
            category TEXT NOT NULL,
            description TEXT NOT NULL,
            amount REAL NOT NULL CHECK(amount > 0),
            is_demo INTEGER NOT NULL DEFAULT 0 CHECK(is_demo IN (0,1)),
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        );
        CREATE TABLE IF NOT EXISTS budgets (
            id INTEGER PRIMARY KEY,
            period_type TEXT NOT NULL CHECK(period_type IN ('Monthly','Yearly')),
            period_key TEXT NOT NULL,
            category TEXT NOT NULL,
            amount REAL NOT NULL CHECK(amount >= 0),
            notes TEXT NOT NULL DEFAULT '',
            UNIQUE(period_type,period_key,category)
        );
        CREATE INDEX IF NOT EXISTS idx_invoice_date ON invoices(invoice_date);
        CREATE INDEX IF NOT EXISTS idx_payment_invoice ON supplier_payments(invoice_id);
        CREATE INDEX IF NOT EXISTS idx_quotes_material ON supplier_quotes(material_id);
        CREATE INDEX IF NOT EXISTS idx_verification_invoice ON invoice_verifications(invoice_id);
        CREATE INDEX IF NOT EXISTS idx_order_distributor ON distributor_orders(distributor_id);
        """)
        # Add the sample-data marker safely for databases created by older versions.
        invoice_columns = {row[1] for row in con.execute("PRAGMA table_info(invoices)")}
        if "is_demo" not in invoice_columns:
            con.execute("ALTER TABLE invoices ADD COLUMN is_demo INTEGER NOT NULL DEFAULT 0 CHECK(is_demo IN (0,1))")
        material_columns = {row[1] for row in con.execute("PRAGMA table_info(raw_materials)")}
        if "is_demo" not in material_columns:
            con.execute("ALTER TABLE raw_materials ADD COLUMN is_demo INTEGER NOT NULL DEFAULT 0 CHECK(is_demo IN (0,1))")
        distributor_columns = {row[1] for row in con.execute("PRAGMA table_info(distributors)")}
        if "is_demo" not in distributor_columns:
            con.execute("ALTER TABLE distributors ADD COLUMN is_demo INTEGER NOT NULL DEFAULT 0 CHECK(is_demo IN (0,1))")
        expense_columns = {row[1] for row in con.execute("PRAGMA table_info(expenses)")}
        if "is_demo" not in expense_columns:
            con.execute("ALTER TABLE expenses ADD COLUMN is_demo INTEGER NOT NULL DEFAULT 0 CHECK(is_demo IN (0,1))")
        quote_columns = {row[1] for row in con.execute("PRAGMA table_info(supplier_quotes)")}
        if "is_approved" not in quote_columns:
            con.execute("ALTER TABLE supplier_quotes ADD COLUMN is_approved INTEGER NOT NULL DEFAULT 0 CHECK(is_approved IN (0,1))")
        if "minimum_order_quantity" not in quote_columns:
            con.execute("ALTER TABLE supplier_quotes ADD COLUMN minimum_order_quantity REAL NOT NULL DEFAULT 0 CHECK(minimum_order_quantity >= 0)")
        if "payment_terms" not in quote_columns:
            con.execute("ALTER TABLE supplier_quotes ADD COLUMN payment_terms TEXT NOT NULL DEFAULT ''")
        order_columns = {row[1] for row in con.execute("PRAGMA table_info(distributor_orders)")}
        if "advance_verified" not in order_columns:
            con.execute("ALTER TABLE distributor_orders ADD COLUMN advance_verified INTEGER NOT NULL DEFAULT 0 CHECK(advance_verified IN (0,1))")
        if "cancellation_material_cost" not in order_columns:
            con.execute("ALTER TABLE distributor_orders ADD COLUMN cancellation_material_cost REAL NOT NULL DEFAULT 0 CHECK(cancellation_material_cost >= 0)")
        if "cancellation_adjustment_amount" not in order_columns:
            con.execute("ALTER TABLE distributor_orders ADD COLUMN cancellation_adjustment_amount REAL NOT NULL DEFAULT 0 CHECK(cancellation_adjustment_amount >= 0)")


def query_df(sql: str, params: tuple = (), db_path: str | Path = DB_PATH):
    """Return query rows as a pandas DataFrame."""
    import pandas as pd

    with connect(db_path) as con:
        return pd.read_sql_query(sql, con, params=params)


def clear_business_data(db_path: str | Path = DB_PATH) -> dict[str, int]:
    """Delete every application-table row, reset row IDs, then verify committed emptiness."""
    delete_order = (
        "invoice_verifications", "supplier_payments", "invoices", "supplier_quotes", "product_material_requirements",
        "order_payments", "order_status_history", "distributor_order_items", "order_material_tracking", "distributor_orders",
        "material_inventory", "inventory_batches", "distributors", "expenses", "budgets", "raw_materials", "suppliers",
        "business_settings",
    )
    with connect(db_path) as con:
        existing = {row[0] for row in con.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'")}
        for table in delete_order:
            if table in existing:
                con.execute(f'DELETE FROM "{table}"')
        if con.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='sqlite_sequence'").fetchone():
            con.execute("DELETE FROM sqlite_sequence")

    # Verify with a new connection after the delete transaction has committed.
    with connect(db_path) as con:
        remaining = {
            table: int(con.execute(f'SELECT COUNT(*) FROM "{table}"').fetchone()[0])
            for table in sorted(existing)
        }
    nonempty = {table: count for table, count in remaining.items() if count}
    if nonempty:
        raise RuntimeError(f"Database clear verification failed; rows remain: {nonempty}")
    return remaining


def reset_demo_data(db_path: str | Path = DB_PATH) -> None:
    """Replace records with clearly marked, fictional INR demonstration data."""
    with connect(db_path) as con:
        for table in ("invoice_verifications", "supplier_payments", "invoices", "supplier_quotes", "product_material_requirements",
                      "order_payments", "order_status_history", "distributor_order_items", "order_material_tracking", "distributor_orders",
                      "distributors", "expenses", "budgets", "material_inventory", "inventory_batches", "raw_materials", "suppliers"):
            con.execute(f"DELETE FROM {table}")

        suppliers = [
            ("SAMPLE · Nutra Ingredients India", "Sample Contact A", "ingredients@supplier-a.example", "00000 00001", "Zinc gluconate, ferrous fumarate, multivitamin premix, tablet excipients"),
            ("SAMPLE · Protein & Nutrition Inputs", "Sample Contact B", "sales@supplier-b.example", "00000 00002", "Whey protein, maltodextrin, vitamin syrup base, flavour systems"),
            ("SAMPLE · Pharma Packaging Works", "Sample Contact C", "orders@supplier-c.example", "00000 00003", "HDPE bottles, PET bottles, caps, labels, cartons, pouches"),
            ("SAMPLE · Liquid Nutrition Ingredients", "Sample Contact D", "trade@supplier-d.example", "00000 00004", "Vitamin premix, mineral premix, syrup base, animal nutrition inputs"),
        ]
        con.executemany("INSERT INTO suppliers(name,contact_person,email,phone,materials) VALUES(?,?,?,?,?)", suppliers)
        supplier_ids = {row[0]: con.execute("SELECT id FROM suppliers WHERE name=?", (row[0],)).fetchone()[0] for row in suppliers}

        materials = [
            ("Zinc gluconate, food grade", "kg", 25, "Example tablet active ingredient"),
            ("Ferrous fumarate, food grade", "kg", 15, "Example iron tablet active ingredient"),
            ("Multivitamin premix", "kg", 12, "Example vitamin blend input"),
            ("Whey protein concentrate 80%", "kg", 100, "Example protein powder ingredient"),
            ("Maltodextrin", "kg", 50, "Example powder carrier"),
            ("Vitamin syrup base", "kg", 40, "Example children’s and liquid supplement base"),
            ("Animal vitamin-mineral premix", "kg", 10, "Example animal liquid supplement input"),
            ("Tablet excipient blend", "kg", 25, "Example food-grade tablet excipients"),
            ("Printed tablet carton", "unit", 1000, "Example secondary packaging"),
            ("Printed product label", "unit", 1000, "Example product label"),
            ("Protein powder pouch, 1 kg", "unit", 500, "Example stand-up pouch"),
            ("HDPE bottle, 100 ml", "unit", 500, "Example syrup bottle"),
            ("CRC cap with induction seal", "unit", 500, "Example child-resistant cap"),
            ("PET bottle, 1 litre", "unit", 250, "Example animal nutrition bottle"),
        ]
        con.executemany("INSERT INTO raw_materials(name,unit,reorder_level,notes) VALUES(?,?,?,?)", materials)
        material_ids = {row[0]: con.execute("SELECT id FROM raw_materials WHERE name=?", (row[0],)).fetchone()[0] for row in materials}
        stock = {
            "Zinc gluconate, food grade": (22, "Sample opening stock"),
            "Ferrous fumarate, food grade": (18, "Sample opening stock"),
            "Multivitamin premix": (15, "Sample opening stock"),
            "Whey protein concentrate 80%": (260, "Sample opening stock"),
            "Maltodextrin": (180, "Sample opening stock"),
            "Vitamin syrup base": (55, "Sample opening stock"),
            "Animal vitamin-mineral premix": (8, "Sample opening stock"),
            "Tablet excipient blend": (42, "Sample opening stock"),
            "Printed tablet carton": (1600, "Sample opening stock"),
            "Printed product label": (3000, "Sample opening stock"),
            "Protein powder pouch, 1 kg": (700, "Sample opening stock"),
            "HDPE bottle, 100 ml": (650, "Sample opening stock"),
            "CRC cap with induction seal": (700, "Sample opening stock"),
            "PET bottle, 1 litre": (220, "Sample opening stock"),
        }
        con.executemany("INSERT INTO material_inventory(material_id,quantity_on_hand,updated_on,notes) VALUES(?,?,?,?)", [(material_ids[name], qty, "2026-12-20", note) for name,(qty,note) in stock.items()])

        quotes = [
            ("Zinc gluconate, food grade", 1, 480, 50, 2, 4.6, 6, 850),
            ("Zinc gluconate, food grade", 4, 495, 50, 3, 4.8, 4, 500),
            ("Ferrous fumarate, food grade", 1, 420, 40, 2, 4.5, 5, 650),
            ("Ferrous fumarate, food grade", 4, 438, 40, 1, 4.7, 4, 450),
            ("Multivitamin premix", 1, 1450, 20, 2, 4.7, 6, 900),
            ("Multivitamin premix", 4, 1510, 20, 4, 4.8, 4, 500),
            ("Whey protein concentrate 80%", 2, 425, 100, 3, 4.5, 8, 2500),
            ("Whey protein concentrate 80%", 4, 448, 100, 1, 4.8, 5, 1800),
            ("Maltodextrin", 2, 78, 100, 1, 4.2, 6, 1200),
            ("Vitamin syrup base", 4, 168, 50, 2, 4.6, 4, 650),
            ("Animal vitamin-mineral premix", 4, 980, 25, 3, 4.7, 7, 700),
            ("Tablet excipient blend", 1, 92, 50, 2, 4.5, 5, 500),
            ("Printed tablet carton", 3, 5.5, 5000, 1, 4.4, 7, 1200),
            ("Printed product label", 3, 1.1, 5000, 0, 4.4, 7, 700),
            ("Protein powder pouch, 1 kg", 3, 14, 3000, 2, 4.6, 6, 1800),
            ("HDPE bottle, 100 ml", 3, 9, 5000, 0, 4.5, 5, 1000),
            ("CRC cap with induction seal", 3, 2.2, 5000, 0, 4.5, 5, 600),
            ("PET bottle, 1 litre", 3, 28, 2000, 2, 4.3, 8, 1600),
        ]
        quote_supplier = {1:suppliers[0][0], 2:suppliers[1][0], 3:suppliers[2][0], 4:suppliers[3][0]}
        con.executemany("INSERT INTO supplier_quotes(supplier_id,material_id,quoted_on,unit_price,quote_quantity,discount_percent,quality_rating,delivery_days,transport_cost,notes) VALUES(?,?,?,?,?,?,?,?,?,?)", [
            (supplier_ids[quote_supplier[supplier_no]], material_ids[material], "2026-12-20", price, qty, discount, quality, days, freight, "Fictional sample quotation")
            for material,supplier_no,price,qty,discount,quality,days,freight in quotes
        ])

        requirements = [
            ("Zinc Tablet Pack (100 tablets)", "Zinc gluconate, food grade", .035),
            ("Zinc Tablet Pack (100 tablets)", "Tablet excipient blend", .060),
            ("Zinc Tablet Pack (100 tablets)", "Printed tablet carton", 1),
            ("Zinc Tablet Pack (100 tablets)", "Printed product label", 1),
            ("Iron Tablet Pack (100 tablets)", "Ferrous fumarate, food grade", .040),
            ("Iron Tablet Pack (100 tablets)", "Tablet excipient blend", .055),
            ("Iron Tablet Pack (100 tablets)", "Printed tablet carton", 1),
            ("Iron Tablet Pack (100 tablets)", "Printed product label", 1),
            ("Multivitamin Tablet Pack (100 tablets)", "Multivitamin premix", .030),
            ("Multivitamin Tablet Pack (100 tablets)", "Tablet excipient blend", .055),
            ("Multivitamin Tablet Pack (100 tablets)", "Printed tablet carton", 1),
            ("Multivitamin Tablet Pack (100 tablets)", "Printed product label", 1),
            ("Protein Powder Pouch (1 kg)", "Whey protein concentrate 80%", .72),
            ("Protein Powder Pouch (1 kg)", "Maltodextrin", .26),
            ("Protein Powder Pouch (1 kg)", "Protein powder pouch, 1 kg", 1),
            ("Protein Powder Pouch (1 kg)", "Printed product label", 1),
            ("Children’s Vitamin Syrup (100 ml bottle)", "Vitamin syrup base", .09),
            ("Children’s Vitamin Syrup (100 ml bottle)", "Multivitamin premix", .001),
            ("Children’s Vitamin Syrup (100 ml bottle)", "HDPE bottle, 100 ml", 1),
            ("Children’s Vitamin Syrup (100 ml bottle)", "CRC cap with induction seal", 1),
            ("Children’s Vitamin Syrup (100 ml bottle)", "Printed product label", 1),
            ("Animal Nutrition Liquid (1 litre bottle)", "Vitamin syrup base", .94),
            ("Animal Nutrition Liquid (1 litre bottle)", "Animal vitamin-mineral premix", .01),
            ("Animal Nutrition Liquid (1 litre bottle)", "PET bottle, 1 litre", 1),
            ("Animal Nutrition Liquid (1 litre bottle)", "CRC cap with induction seal", 1),
            ("Animal Nutrition Liquid (1 litre bottle)", "Printed product label", 1),
        ]
        con.executemany("INSERT INTO product_material_requirements(product_name,material_id,quantity_per_unit) VALUES(?,?,?)", [(product,material_ids[material],qty) for product,material,qty in requirements])

        invoices = [
            (supplier_ids[suppliers[0][0]], "SAMPLE-ING-2601", "2026-12-02", "2027-01-01", "Zinc gluconate, food grade", 50, 480, 24000),
            (supplier_ids[suppliers[2][0]], "SAMPLE-PKG-2602", "2026-12-10", "2027-01-09", "HDPE bottle, 100 ml", 1000, 9, 9000),
            (supplier_ids[suppliers[3][0]], "SAMPLE-PREM-2603", "2026-12-14", "2027-01-13", "Multivitamin premix", 20, 1450, 29000),
        ]
        con.executemany("INSERT INTO invoices(supplier_id,invoice_number,invoice_date,due_date,material,quantity,unit_price,total_amount) VALUES(?,?,?,?,?,?,?,?)", invoices)
        con.execute("INSERT INTO supplier_payments(invoice_id,payment_date,amount,method,reference,notes) VALUES((SELECT id FROM invoices WHERE invoice_number='SAMPLE-ING-2601'),'2026-12-12',10000,'Bank transfer','SAMPLE-TR-1','Fictional sample payment')")

        for key,value in (("advance_material_coverage_percent",100),("cancellation_refund_percent",80),("cancellation_fee",0),("large_order_threshold_inr",250000)):
            con.execute("INSERT INTO business_settings(setting_key,setting_value) VALUES(?,?) ON CONFLICT(setting_key) DO UPDATE SET setting_value=excluded.setting_value", (key,str(value)))
        distributors = [
            ("SAMPLE · Regional Wellness Trade", "Sample Buyer A", "orders@distributor-a.example", "00000 00011", "Fictional demonstration account"),
            ("SAMPLE · Family Nutrition Supply", "Sample Buyer B", "buying@distributor-b.example", "00000 00012", "Fictional demonstration account"),
        ]
        con.executemany("INSERT INTO distributors(name,contact_person,email,phone,notes) VALUES(?,?,?,?,?)", distributors)
        dist_ids = {row[0]:con.execute("SELECT id FROM distributors WHERE name=?", (row[0],)).fetchone()[0] for row in distributors}
        zinc_product = "Zinc Tablet Pack (100 tablets)"
        protein_product = "Protein Powder Pouch (1 kg)"
        syrup_product = "Children’s Vitamin Syrup (100 ml bottle)"
        # Values are clearly fictional and use plausible INR-scale order totals.
        cur = con.execute("INSERT INTO distributor_orders(distributor_id,order_number,order_date,status,total_value,estimated_material_cost,advance_required) VALUES(?,?,?,'Confirmed',?,?,?)", (dist_ids[distributors[0][0]],"SAMPLE-ORD-1001","2026-12-15",187500,45000,45000))
        order_one = cur.lastrowid
        con.execute("INSERT INTO distributor_order_items(order_id,product_name,quantity,unit_price,estimated_material_cost) VALUES(?,?,?,?,?)", (order_one,zinc_product,1500,125,45000))
        con.execute("INSERT INTO order_status_history(order_id,from_status,to_status,note) VALUES(?,NULL,'Pending','Fictional sample order created')", (order_one,))
        con.execute("INSERT INTO order_status_history(order_id,from_status,to_status,note) VALUES(?,'Pending','Confirmed','Fictional sample confirmation')", (order_one,))
        con.execute("INSERT INTO order_payments(order_id,payment_date,payment_type,amount,reference,notes) VALUES(?,'2026-12-16','Advance',30000,'SAMPLE-ADV-1','Fictional sample payment')", (order_one,))
        cur = con.execute("INSERT INTO distributor_orders(distributor_id,order_number,order_date,status,total_value,estimated_material_cost,advance_required) VALUES(?,?,?,'Pending',?,?,?)", (dist_ids[distributors[1][0]],"SAMPLE-ORD-1002","2026-12-18",550000,354000,354000))
        order_two = cur.lastrowid
        con.execute("INSERT INTO distributor_order_items(order_id,product_name,quantity,unit_price,estimated_material_cost) VALUES(?,?,?,?,?)", (order_two,protein_product,1000,550,354000))
        con.execute("INSERT INTO order_status_history(order_id,from_status,to_status,note) VALUES(?,NULL,'Pending','Fictional sample order created')", (order_two,))
        cur = con.execute("INSERT INTO distributor_orders(distributor_id,order_number,order_date,status,total_value,estimated_material_cost,advance_required,cancellation_refund_due,cancellation_refund_percent) VALUES(?,?,?,'Cancelled',?,?,?,0,80)", (dist_ids[distributors[0][0]],"SAMPLE-ORD-1003","2026-12-05",92500,22000,22000))
        order_three = cur.lastrowid
        con.execute("INSERT INTO distributor_order_items(order_id,product_name,quantity,unit_price,estimated_material_cost) VALUES(?,?,?,?,?)", (order_three,syrup_product,500,185,22000))
        con.execute("INSERT INTO order_status_history(order_id,from_status,to_status,note) VALUES(?,NULL,'Pending','Fictional sample order created')", (order_three,))
        con.execute("INSERT INTO order_status_history(order_id,from_status,to_status,note) VALUES(?,'Pending','Cancelled','Sample cancellation: buyer plan changed')", (order_three,))

        con.executemany("INSERT INTO expenses(expense_date,category,description,amount) VALUES(?,?,?,?)", [
            ("2026-12-05","Packaging","Sample bottles and caps",54000),
            ("2026-12-09","Electricity","Sample production utilities",28500),
            ("2026-12-18","Employee salaries","Sample monthly production payroll",420000),
            ("2026-12-21","Printing","Sample cartons and labels",32500),
            ("2026-12-23","Raw materials","Sample tablet excipient purchase",46000),
        ])
        con.executemany("INSERT INTO budgets(period_type,period_key,category,amount,notes) VALUES(?,?,?,?,?)", [
            ("Monthly","2026-12","Packaging",80000,"Sample December packaging plan"),
            ("Monthly","2026-12","Electricity",40000,"Sample December utilities plan"),
            ("Monthly","2026-12","Employee salaries",450000,"Sample December payroll plan"),
            ("Monthly","2026-12","Printing",45000,"Sample December print plan"),
            ("Monthly","2026-12","Raw materials",150000,"Sample December materials plan"),
            ("Yearly","2026","Packaging",960000,"Sample annual packaging budget"),
            ("Yearly","2026","Electricity",480000,"Sample annual utilities budget"),
            ("Yearly","2026","Employee salaries",5400000,"Sample annual payroll budget"),
            ("Yearly","2026","Printing",540000,"Sample annual printing budget"),
            ("Yearly","2026","Raw materials",1800000,"Sample annual materials budget"),
        ])
