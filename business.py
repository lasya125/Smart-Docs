"""Validation and business rules for suppliers, invoices, and payments."""

from __future__ import annotations

from datetime import date, timedelta
from pathlib import Path

from database import DB_PATH, connect


class BusinessError(ValueError):
    """A user-correctable business rule or input error."""


def format_inr(value: float, decimals: int = 2) -> str:
    """Format rupees with Indian digit grouping, for example ₹1,00,000.00."""
    amount = round(float(value or 0), decimals)
    sign = "−" if amount < 0 else ""
    formatted = f"{abs(amount):.{decimals}f}"
    whole, fraction = formatted.split(".") if decimals else (formatted, "")
    if len(whole) > 3:
        head, tail = whole[:-3], whole[-3:]
        pairs = []
        while head:
            pairs.insert(0, head[-2:])
            head = head[:-2]
        whole = ",".join(pairs + [tail])
    return f"₹{sign}{whole}" + (f".{fraction}" if decimals else "")


def save_supplier(data: dict, supplier_id: int | None = None, db_path: str | Path = DB_PATH) -> int:
    name = str(data.get("name", "")).strip()
    if not name:
        raise BusinessError("Supplier name is required.")
    fields = [name] + [str(data.get(k, "")).strip() for k in ("contact_person", "email", "phone", "address", "materials", "notes")]
    try:
        with connect(db_path) as con:
            if supplier_id is None:
                cur = con.execute("INSERT INTO suppliers(name,contact_person,email,phone,address,materials,notes) VALUES(?,?,?,?,?,?,?)", fields)
                return int(cur.lastrowid)
            con.execute("UPDATE suppliers SET name=?,contact_person=?,email=?,phone=?,address=?,materials=?,notes=? WHERE id=?", fields + [supplier_id])
            if con.total_changes == 0:
                raise BusinessError("Supplier not found.")
            return supplier_id
    except Exception as exc:
        if "UNIQUE constraint failed" in str(exc):
            raise BusinessError("A supplier with this name already exists.") from exc
        raise


def delete_supplier(supplier_id: int, db_path: str | Path = DB_PATH) -> None:
    with connect(db_path) as con:
        try:
            cur = con.execute("DELETE FROM suppliers WHERE id=?", (supplier_id,))
        except Exception as exc:
            if "FOREIGN KEY constraint failed" in str(exc):
                raise BusinessError("This supplier has invoices and cannot be deleted. Edit the record instead.") from exc
            raise
        if cur.rowcount == 0:
            raise BusinessError("Supplier not found.")


def save_invoice(data: dict, db_path: str | Path = DB_PATH) -> int:
    supplier_id = int(data["supplier_id"])
    number = str(data.get("invoice_number", "")).strip()
    material = str(data.get("material", "")).strip()
    if not number or not material:
        raise BusinessError("Invoice number and material are required.")
    quantity, price = float(data["quantity"]), float(data["unit_price"])
    if quantity <= 0 or price < 0:
        raise BusinessError("Quantity must be positive and unit price cannot be negative.")
    total = round(quantity * price, 2)
    try:
        with connect(db_path) as con:
            cur = con.execute("INSERT INTO invoices(supplier_id,invoice_number,invoice_date,due_date,material,quantity,unit_price,total_amount,pdf_filename,is_demo) VALUES(?,?,?,?,?,?,?,?,?,?)", (supplier_id, number, str(data["invoice_date"]), str(data.get("due_date") or "") or None, material, quantity, price, total, str(data.get("pdf_filename", "")), int(bool(data.get("is_demo", False)))))
            return int(cur.lastrowid)
    except Exception as exc:
        if "UNIQUE constraint failed" in str(exc):
            raise BusinessError("Duplicate invoice: this supplier already has that invoice number.") from exc
        raise


def record_supplier_payment(invoice_id: int, amount: float, payment_date: str, method: str = "Bank transfer", reference: str = "", notes: str = "", db_path: str | Path = DB_PATH) -> int:
    amount = round(float(amount), 2)
    if amount <= 0:
        raise BusinessError("Payment amount must be greater than zero.")
    with connect(db_path) as con:
        invoice = con.execute("SELECT total_amount FROM invoices WHERE id=?", (invoice_id,)).fetchone()
        if invoice is None:
            raise BusinessError("Invoice not found.")
        paid = con.execute("SELECT COALESCE(SUM(amount),0) FROM supplier_payments WHERE invoice_id=?", (invoice_id,)).fetchone()[0]
        if amount > round(invoice[0] - paid, 2):
            raise BusinessError("Payment exceeds the invoice's outstanding amount.")
        cur = con.execute("INSERT INTO supplier_payments(invoice_id,payment_date,amount,method,reference,notes) VALUES(?,?,?,?,?,?)", (invoice_id, payment_date, amount, method.strip(), reference.strip(), notes.strip()))
        return int(cur.lastrowid)


def invoice_status(total: float, paid: float, due_date: str | None, today: date | None = None) -> str:
    today = today or date.today()
    if paid >= total - 0.005:
        return "Paid"
    if paid > 0:
        return "Partially paid"
    if due_date and date.fromisoformat(due_date) < today:
        return "Overdue"
    return "Pending"


def extract_invoice_pdf(file_bytes: bytes) -> dict:
    """Extract PDF text; return suggested fields for human review."""
    try:
        import pymupdf
        with pymupdf.open(stream=file_bytes, filetype="pdf") as pdf:
            text = "\n".join(page.get_text() for page in pdf)
    except Exception as exc:
        raise BusinessError(f"Could not read this PDF: {exc}") from exc
    import re
    number = re.search(r"(?:invoice\s*(?:no|number|#)?\s*[:#-]?\s*)([A-Z0-9][A-Z0-9/-]+)", text, re.I)
    date_match = re.search(r"\b(20\d{2}[-/]\d{1,2}[-/]\d{1,2})\b", text)
    return {"text": text, "invoice_number": number.group(1) if number else "", "invoice_date": date_match.group(1).replace("/", "-") if date_match else date.today().isoformat()}


def save_raw_material(name: str, unit: str, reorder_level: float, notes: str = "", db_path: str | Path = DB_PATH, is_demo: bool = False) -> int:
    name, unit = name.strip(), unit.strip()
    if not name or not unit or float(reorder_level) < 0:
        raise BusinessError("Material name and unit are required; reorder level cannot be negative.")
    try:
        with connect(db_path) as con:
            cur = con.execute("INSERT INTO raw_materials(name,unit,reorder_level,notes,is_demo) VALUES(?,?,?,?,?)", (name, unit, float(reorder_level), notes.strip(), int(bool(is_demo))))
            return int(cur.lastrowid)
    except Exception as exc:
        if "UNIQUE constraint failed" in str(exc):
            raise BusinessError("A raw material with this name already exists.") from exc
        raise


def save_supplier_quote(data: dict, db_path: str | Path = DB_PATH) -> int:
    price, quantity = float(data["unit_price"]), float(data["quote_quantity"])
    discount, quality = float(data.get("discount_percent", 0)), float(data.get("quality_rating", 3))
    transport, delivery = float(data.get("transport_cost", 0)), int(data.get("delivery_days", 7))
    moq = float(data.get("minimum_order_quantity", quantity))
    if price < 0 or quantity <= 0 or not 0 <= discount <= 100 or not 1 <= quality <= 5 or transport < 0 or delivery < 0 or moq < 0:
        raise BusinessError("Check the quote values: quantity must be positive, quality 1–5, and costs/discount/delivery valid.")
    with connect(db_path) as con:
        cur = con.execute("INSERT INTO supplier_quotes(supplier_id,material_id,quoted_on,unit_price,quote_quantity,discount_percent,quality_rating,delivery_days,transport_cost,notes,is_approved,minimum_order_quantity,payment_terms) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)", (int(data["supplier_id"]), int(data["material_id"]), str(data["quoted_on"]), price, quantity, discount, quality, delivery, transport, str(data.get("notes", "")).strip(), int(bool(data.get("is_approved", False))), moq, str(data.get("payment_terms", "")).strip()))
        return int(cur.lastrowid)


def set_supplier_quote_approval(quote_id: int, approved: bool = True, db_path: str | Path = DB_PATH) -> None:
    """Mark a quotation as reviewed for invoice verification."""
    with connect(db_path) as con:
        cur = con.execute("UPDATE supplier_quotes SET is_approved=? WHERE id=?", (int(bool(approved)), int(quote_id)))
        if cur.rowcount == 0:
            raise BusinessError("Supplier quotation not found.")


def _normalise_material_name(value: str) -> str:
    import re
    return re.sub(r"[^a-z0-9]+", " ", str(value).casefold()).strip()


def supplier_quotes_for_invoice(invoice_id: int, approved_only: bool = False, db_path: str | Path = DB_PATH) -> list[dict]:
    """Return same-supplier quotations whose material name matches the invoice."""
    with connect(db_path) as con:
        invoice = con.execute("SELECT supplier_id,material FROM invoices WHERE id=?", (int(invoice_id),)).fetchone()
        if invoice is None:
            raise BusinessError("Invoice not found.")
        rows = con.execute("""SELECT q.*,s.name AS supplier,m.name AS quote_material,m.unit
            FROM supplier_quotes q JOIN suppliers s ON s.id=q.supplier_id
            JOIN raw_materials m ON m.id=q.material_id
            WHERE q.supplier_id=? AND (?=0 OR q.is_approved=1)
            ORDER BY q.quoted_on DESC,q.id DESC""", (int(invoice["supplier_id"]), int(bool(approved_only)))).fetchall()
    invoice_material = _normalise_material_name(invoice["material"])
    matches = []
    for row in rows:
        quote_material = _normalise_material_name(row["quote_material"])
        if invoice_material == quote_material or invoice_material in quote_material or quote_material in invoice_material:
            matches.append(dict(row))
    return matches


def verify_invoice_against_quote(invoice_id: int, quote_id: int, db_path: str | Path = DB_PATH) -> int:
    """Save an immutable comparison snapshot against an approved matching quote."""
    with connect(db_path) as con:
        row = con.execute("""SELECT i.id invoice_id,i.supplier_id,i.material,i.quantity invoice_quantity,
            i.unit_price invoice_unit_price,i.total_amount invoice_total,
            q.id quote_id,q.supplier_id quote_supplier_id,m.name quote_material,
            q.quote_quantity,q.unit_price quote_unit_price,q.discount_percent
            FROM invoices i JOIN supplier_quotes q ON q.id=?
            JOIN raw_materials m ON m.id=q.material_id WHERE i.id=?""", (int(quote_id), int(invoice_id))).fetchone()
    if row is None:
        raise BusinessError("Invoice or supplier quotation not found.")
    if row["supplier_id"] != row["quote_supplier_id"]:
        raise BusinessError("Choose a quotation from the invoice's supplier.")
    if not _normalise_material_name(row["material"]) or not (
        _normalise_material_name(row["material"]) == _normalise_material_name(row["quote_material"])
        or _normalise_material_name(row["material"]) in _normalise_material_name(row["quote_material"])
        or _normalise_material_name(row["quote_material"]) in _normalise_material_name(row["material"])
    ):
        raise BusinessError("The quotation material does not match the invoice material.")
    with connect(db_path) as con:
        approved = con.execute("SELECT is_approved FROM supplier_quotes WHERE id=?", (int(quote_id),)).fetchone()
    if approved is None or not approved["is_approved"]:
        raise BusinessError("Approve this supplier quotation before verifying the invoice.")

    expected_price = round(float(row["quote_unit_price"]) * (1 - float(row["discount_percent"]) / 100), 4)
    quantity_difference = round(float(row["invoice_quantity"]) - float(row["quote_quantity"]), 4)
    unit_price_difference = round(float(row["invoice_unit_price"]) - expected_price, 4)
    reference_total = round(float(row["quote_quantity"]) * expected_price, 2)
    invoice_total = round(float(row["invoice_total"]), 2)
    potential_extra = round(max(0.0, invoice_total - reference_total), 2)
    mismatch = abs(quantity_difference) > 0.0001 or abs(unit_price_difference) > 0.005
    status = "Needs review" if mismatch else "No discrepancy"

    with connect(db_path) as con:
        cur = con.execute("""INSERT INTO invoice_verifications(
            invoice_id,supplier_quote_id,invoice_quantity,reference_quantity,quantity_difference,
            invoice_unit_price,reference_unit_price,unit_price_difference,invoice_total,
            reference_total,potential_extra_amount,status)
            VALUES(?,?,?,?,?,?,?,?,?,?,?,?)""", (
            int(invoice_id), int(quote_id), float(row["invoice_quantity"]), float(row["quote_quantity"]),
            quantity_difference, float(row["invoice_unit_price"]), expected_price,
            unit_price_difference, invoice_total, reference_total, potential_extra, status,
        ))
        return int(cur.lastrowid)


def resolve_invoice_verification(verification_id: int, resolution_note: str = "", db_path: str | Path = DB_PATH) -> None:
    with connect(db_path) as con:
        cur = con.execute("""UPDATE invoice_verifications
            SET status='Resolved',resolution_note=?,resolved_at=CURRENT_TIMESTAMP
            WHERE id=? AND status='Needs review'""", (resolution_note.strip(), int(verification_id)))
        if cur.rowcount == 0:
            raise BusinessError("Open invoice discrepancy not found.")


def recommend_suppliers(material_id: int, db_path: str | Path = DB_PATH) -> list[dict]:
    """Score quotes transparently across landed price, quality, speed and freight."""
    with connect(db_path) as con:
        rows = con.execute("""SELECT q.*,s.name supplier,m.name material,m.unit FROM supplier_quotes q
            JOIN suppliers s ON s.id=q.supplier_id JOIN raw_materials m ON m.id=q.material_id
            WHERE q.material_id=? ORDER BY q.quoted_on DESC,q.id DESC""", (int(material_id),)).fetchall()
    if not rows:
        return []
    # Keep the newest quote per supplier so stale pricing does not dominate.
    newest = {}
    for row in rows:
        newest.setdefault(row["supplier_id"], row)
    offers = [dict(row) for row in newest.values()]
    for row in offers:
        row["landed_unit_cost"] = row["unit_price"] * (1 - row["discount_percent"] / 100) + row["transport_cost"] / row["quote_quantity"]
        comparison_quantity = row["minimum_order_quantity"] or row["quote_quantity"]
        row["total_purchasing_cost"] = comparison_quantity * row["unit_price"] * (1 - row["discount_percent"] / 100) + row["transport_cost"]
    ranges = {key: (min(row[key] for row in offers), max(row[key] for row in offers)) for key in ("landed_unit_cost", "delivery_days", "transport_cost")}
    for row in offers:
        def lower_is_better(key):
            low, high = ranges[key]
            return 100.0 if high == low else 100 * (high - row[key]) / (high - low)
        cost_score = lower_is_better("landed_unit_cost")
        delivery_score = lower_is_better("delivery_days")
        freight_score = lower_is_better("transport_cost")
        quality_score = (row["quality_rating"] - 1) * 25
        row["score"] = round(.4 * cost_score + .3 * quality_score + .2 * delivery_score + .1 * freight_score, 1)
        row["score_explanation"] = "Weighted: landed cost 40%, quality 30%, delivery speed 20%, transport cost 10%."
    return sorted(offers, key=lambda row: row["score"], reverse=True)


def save_product_requirement(product_name: str, material_id: int, quantity_per_unit: float, db_path: str | Path = DB_PATH) -> None:
    product_name = product_name.strip()
    if not product_name or float(quantity_per_unit) <= 0:
        raise BusinessError("Product name is required and material quantity must be positive.")
    with connect(db_path) as con:
        con.execute("INSERT INTO product_material_requirements(product_name,material_id,quantity_per_unit) VALUES(?,?,?) ON CONFLICT(product_name,material_id) DO UPDATE SET quantity_per_unit=excluded.quantity_per_unit", (product_name, int(material_id), float(quantity_per_unit)))


def save_distributor(data: dict, db_path: str | Path = DB_PATH, distributor_id: int | None = None) -> int:
    name = str(data.get("name", "")).strip()
    if not name:
        raise BusinessError("Distributor name is required.")
    try:
        with connect(db_path) as con:
            if distributor_id is not None:
                cur = con.execute("UPDATE distributors SET name=?,contact_person=?,email=?,phone=?,address=?,notes=? WHERE id=?", (name, str(data.get("contact_person", "")).strip(), str(data.get("email", "")).strip(), str(data.get("phone", "")).strip(), str(data.get("address", "")).strip(), str(data.get("notes", "")).strip(), int(distributor_id)))
                if cur.rowcount == 0:
                    raise BusinessError("Distributor not found.")
                return int(distributor_id)
            cur = con.execute("INSERT INTO distributors(name,contact_person,email,phone,address,notes,is_demo) VALUES(?,?,?,?,?,?,?)", (name, str(data.get("contact_person", "")).strip(), str(data.get("email", "")).strip(), str(data.get("phone", "")).strip(), str(data.get("address", "")).strip(), str(data.get("notes", "")).strip(), int(bool(data.get("is_demo", False)))))
            return int(cur.lastrowid)
    except Exception as exc:
        if "UNIQUE constraint failed" in str(exc):
            raise BusinessError("A distributor with this name already exists.") from exc
        raise


def set_business_setting(key: str, value: float, db_path: str | Path = DB_PATH) -> None:
    allowed = {"advance_material_coverage_percent", "cancellation_refund_percent", "cancellation_fee", "large_order_threshold_inr"}
    if key not in allowed or float(value) < 0 or (key.endswith("percent") and float(value) > 100):
        raise BusinessError("Invalid policy value.")
    with connect(db_path) as con:
        con.execute("INSERT INTO business_settings(setting_key,setting_value) VALUES(?,?) ON CONFLICT(setting_key) DO UPDATE SET setting_value=excluded.setting_value", (key, str(float(value))))


def get_business_setting(key: str, default: float, db_path: str | Path = DB_PATH) -> float:
    with connect(db_path) as con:
        row = con.execute("SELECT setting_value FROM business_settings WHERE setting_key=?", (key,)).fetchone()
    return float(row[0]) if row else float(default)


def estimate_product_material_cost(product_name: str, quantity: float, db_path: str | Path = DB_PATH) -> tuple[float, list[dict]]:
    if float(quantity) <= 0:
        raise BusinessError("Order quantity must be positive.")
    with connect(db_path) as con:
        reqs = con.execute("SELECT r.quantity_per_unit,m.id material_id,m.name material,m.unit FROM product_material_requirements r JOIN raw_materials m ON m.id=r.material_id WHERE r.product_name=? COLLATE NOCASE", (product_name.strip(),)).fetchall()
    if not reqs:
        raise BusinessError(f"No material requirements are configured for {product_name}.")
    breakdown = []
    total = 0.0
    for req in reqs:
        offers = recommend_suppliers(req["material_id"], db_path)
        if not offers:
            raise BusinessError(f"No current supplier quote is available for {req['material']}.")
        per_product = req["quantity_per_unit"] * offers[0]["landed_unit_cost"]
        extended = per_product * float(quantity)
        breakdown.append({"material":req["material"],"unit":req["unit"],"quantity":req["quantity_per_unit"]*float(quantity),"supplier":offers[0]["supplier"],"estimated_cost":extended})
        total += extended
    return round(total, 2), breakdown


def create_distributor_order(distributor_id: int, order_number: str, order_date: str, items: list[dict], db_path: str | Path = DB_PATH) -> tuple[int, float, float]:
    if not order_number.strip() or not items:
        raise BusinessError("Order number and at least one product line are required.")
    total_value = material_cost = 0.0
    item_rows = []
    for item in items:
        product = str(item.get("product_name", "")).strip()
        qty, price = float(item.get("quantity", 0)), float(item.get("unit_price", 0))
        if not product or qty <= 0 or price < 0:
            raise BusinessError("Each order line needs a product, positive quantity, and non-negative unit price.")
        cost, _ = estimate_product_material_cost(product, qty, db_path)
        total_value += qty * price
        material_cost += cost
        item_rows.append((product, qty, price, cost))
    with connect(db_path) as con:
        # Production confirmation requires full funding of the estimated raw-material bill.
        advance = round(material_cost, 2)
        try:
            cur = con.execute("INSERT INTO distributor_orders(distributor_id,order_number,order_date,total_value,estimated_material_cost,advance_required) VALUES(?,?,?,?,?,?)", (int(distributor_id), order_number.strip(), order_date, round(total_value,2), round(material_cost,2), advance))
        except Exception as exc:
            if "UNIQUE constraint failed" in str(exc):
                raise BusinessError("That order number already exists.") from exc
            raise
        order_id = int(cur.lastrowid)
        con.executemany("INSERT INTO distributor_order_items(order_id,product_name,quantity,unit_price,estimated_material_cost) VALUES(?,?,?,?,?)", [(order_id, *row) for row in item_rows])
        con.execute("INSERT INTO order_status_history(order_id,from_status,to_status,note) VALUES(?,NULL,'Pending','Order created by user')", (order_id,))
    return order_id, round(total_value,2), advance


def set_order_status(order_id: int, status: str, event_date: str | None = None, db_path: str | Path = DB_PATH) -> None:
    statuses = {"Pending", "Confirmed", "In Production", "Delivered"}
    if status not in statuses:
        raise BusinessError("Choose Pending, Confirmed, In Production, or Delivered. Use cancellation policy to cancel.")
    with connect(db_path) as con:
        previous = con.execute("SELECT status,estimated_material_cost,advance_verified FROM distributor_orders WHERE id=?", (int(order_id),)).fetchone()
        if previous is None:
            raise BusinessError("Order not found or already cancelled.")
        if status in {"Confirmed", "In Production", "Delivered"}:
            received = con.execute("SELECT COALESCE(SUM(CASE WHEN payment_type='Refund' THEN -amount ELSE amount END),0) FROM order_payments WHERE order_id=?", (int(order_id),)).fetchone()[0]
            if received + .005 < float(previous["estimated_material_cost"]):
                raise BusinessError("The full required raw-material advance must be received before confirming production.")
            if not previous["advance_verified"]:
                raise BusinessError("Verify the received raw-material advance before confirming production.")
        if status == "In Production" and previous["status"] not in {"Confirmed", "In Production"}:
            raise BusinessError("Confirm the fully funded order before starting production.")
        if status == "Delivered" and previous["status"] not in {"In Production", "Delivered"}:
            raise BusinessError("Move the confirmed order to In Production before marking it delivered.")
        if status == "Delivered":
            delivered = event_date or date.today().isoformat()
            due = (date.fromisoformat(delivered) + timedelta(days=60)).isoformat()
            cur = con.execute("UPDATE distributor_orders SET status=?,delivered_date=?,credit_due_date=? WHERE id=? AND status!='Cancelled'", (status, delivered, due, int(order_id)))
        else:
            cur = con.execute("UPDATE distributor_orders SET status=? WHERE id=? AND status!='Cancelled'", (status, int(order_id)))
        if cur.rowcount == 0:
            raise BusinessError("Order not found or already cancelled.")
        if previous["status"] != status:
            note = f"Delivered on {delivered}" if status == "Delivered" else "Status updated by user"
            con.execute("INSERT INTO order_status_history(order_id,from_status,to_status,note) VALUES(?,?,?,?)", (int(order_id),previous["status"],status,note))


def cancel_distributor_order(order_id: int, db_path: str | Path = DB_PATH, reason: str = "") -> float:
    with connect(db_path) as con:
        order = con.execute("SELECT * FROM distributor_orders WHERE id=?", (int(order_id),)).fetchone()
        if order is None or order["status"] == "Cancelled":
            raise BusinessError("Order not found or already cancelled.")
        received = con.execute("SELECT COALESCE(SUM(CASE WHEN payment_type='Refund' THEN -amount ELSE amount END),0) FROM order_payments WHERE order_id=?", (int(order_id),)).fetchone()[0]
        policy = {"cancellation_refund_percent":100.0,"cancellation_fee":0.0}
        policy.update({row["setting_key"]:float(row["setting_value"]) for row in con.execute("SELECT setting_key,setting_value FROM business_settings")})
        material_cost = con.execute("SELECT COALESCE(SUM(purchased_cost),0) FROM order_material_tracking WHERE order_id=?", (int(order_id),)).fetchone()[0]
        policy_refund = max(0.0, min(received, received * policy["cancellation_refund_percent"] / 100 - policy["cancellation_fee"]))
        adjustment = min(float(material_cost), policy_refund)
        refund = max(0.0, policy_refund - adjustment)
        con.execute("UPDATE distributor_orders SET status='Cancelled',cancellation_refund_due=?,cancellation_fee=?,cancellation_refund_percent=?,cancellation_material_cost=?,cancellation_adjustment_amount=? WHERE id=?", (round(refund,2), policy["cancellation_fee"], policy["cancellation_refund_percent"], round(float(material_cost),2), round(adjustment,2), int(order_id)))
        detail = f"; purchased material cost {material_cost:.2f}, proposed adjustment {adjustment:.2f}, refund review {refund:.2f}"
        con.execute("INSERT INTO order_status_history(order_id,from_status,to_status,note) VALUES(?,?,'Cancelled',?)", (int(order_id),order["status"],(reason.strip() or "Cancellation recorded by user") + detail))
        return round(refund,2)


def verify_order_advance(order_id: int, db_path: str | Path = DB_PATH) -> None:
    """Mark a fully received required raw-material advance as reviewed by a person."""
    with connect(db_path) as con:
        order = con.execute("SELECT estimated_material_cost,status FROM distributor_orders WHERE id=?", (int(order_id),)).fetchone()
        if order is None or order["status"] == "Cancelled":
            raise BusinessError("Active order not found.")
        received = con.execute("SELECT COALESCE(SUM(CASE WHEN payment_type='Refund' THEN -amount ELSE amount END),0) FROM order_payments WHERE order_id=?", (int(order_id),)).fetchone()[0]
        if float(received) + .005 < float(order["estimated_material_cost"]):
            raise BusinessError("The full required raw-material advance has not been received.")
        con.execute("UPDATE distributor_orders SET advance_verified=1 WHERE id=?", (int(order_id),))


def get_order_payment_issues(db_path: str | Path = DB_PATH) -> list[dict]:
    """List active confirmed/production orders that fail the current payment gate.

    This is a read-only legacy-data audit. It never changes order status or payments.
    """
    with connect(db_path) as con:
        rows = con.execute("""SELECT o.id,o.order_number,o.status,d.name AS distributor,
            o.estimated_material_cost AS required_advance,o.advance_verified,
            COALESCE(SUM(CASE WHEN p.payment_type='Refund' THEN -p.amount ELSE p.amount END),0) AS amount_received
            FROM distributor_orders o JOIN distributors d ON d.id=o.distributor_id
            LEFT JOIN order_payments p ON p.order_id=o.id
            WHERE o.status IN ('Confirmed','In Production') GROUP BY o.id ORDER BY o.order_date,o.order_number""").fetchall()
    issues = []
    for row in rows:
        remaining = max(0.0,float(row["required_advance"])-float(row["amount_received"]))
        reasons = []
        if remaining > .005:
            reasons.append("Required raw-material advance is incomplete")
        if not row["advance_verified"]:
            reasons.append("Advance has not been manually verified")
        if reasons:
            issues.append({**dict(row),"remaining_amount":round(remaining,2),"payment_status":"; ".join(reasons)})
    return issues


def order_material_breakdown(order_id: int, db_path: str | Path = DB_PATH) -> list[dict]:
    """Calculate material needs, estimated purchasing cost, stock and order allocations."""
    with connect(db_path) as con:
        lines = con.execute("SELECT product_name,quantity FROM distributor_order_items WHERE order_id=?", (int(order_id),)).fetchall()
        tracking = {row["material_id"]: dict(row) for row in con.execute("SELECT * FROM order_material_tracking WHERE order_id=?", (int(order_id),)).fetchall()}
        requirements = []
        for line in lines:
            for req in con.execute("SELECT m.id,m.name,m.unit,r.quantity_per_unit FROM product_material_requirements r JOIN raw_materials m ON m.id=r.material_id WHERE r.product_name=? COLLATE NOCASE", (line["product_name"],)):
                requirements.append((req["id"],req["name"],req["unit"],float(req["quantity_per_unit"])*float(line["quantity"])))
    totals = {}
    for material_id,name,unit,quantity in requirements:
        item = totals.setdefault(material_id,{"material_id":material_id,"material":name,"unit":unit,"required_quantity":0.0})
        item["required_quantity"] += quantity
    result = []
    for material_id,item in totals.items():
        offers = recommend_suppliers(material_id, db_path)
        unit_cost = float(offers[0]["landed_unit_cost"]) if offers else 0.0
        with connect(db_path) as con:
            stock_row = con.execute("SELECT quantity_on_hand FROM material_inventory WHERE material_id=?", (material_id,)).fetchone()
            expired = con.execute("SELECT COALESCE(SUM(quantity),0) FROM inventory_batches WHERE material_id=? AND expiry_date IS NOT NULL AND expiry_date<?", (material_id,date.today().isoformat())).fetchone()[0]
            allocated_elsewhere = con.execute("SELECT COALESCE(SUM(t.allocated_quantity),0) FROM order_material_tracking t JOIN distributor_orders o ON o.id=t.order_id WHERE t.material_id=? AND t.order_id<>? AND o.status NOT IN ('Cancelled','Delivered')", (material_id,int(order_id))).fetchone()[0]
        available = max(0.0,(float(stock_row[0]) if stock_row else 0.0)-float(expired)-float(allocated_elsewhere))
        actual = tracking.get(material_id,{})
        item.update({"estimated_unit_cost":unit_cost,"estimated_cost":round(item["required_quantity"]*unit_cost,2),"available_stock":available,"shortage":max(0,round(item["required_quantity"]-available,3)),"purchased_quantity":float(actual.get("purchased_quantity",0)),"allocated_quantity":float(actual.get("allocated_quantity",0)),"purchased_cost":float(actual.get("purchased_cost",0)),"recommended_supplier":offers[0]["supplier"] if offers else "No quote"})
        result.append(item)
    return result


def save_order_material_tracking(order_id: int, material_id: int, purchased_quantity: float, allocated_quantity: float, purchased_cost: float, notes: str = "", db_path: str | Path = DB_PATH) -> None:
    values = (float(purchased_quantity),float(allocated_quantity),float(purchased_cost))
    if any(value < 0 for value in values):
        raise BusinessError("Purchased and allocated quantities and costs cannot be negative.")
    with connect(db_path) as con:
        if not con.execute("SELECT 1 FROM distributor_orders WHERE id=?", (int(order_id),)).fetchone():
            raise BusinessError("Order not found.")
        con.execute("INSERT INTO order_material_tracking(order_id,material_id,purchased_quantity,allocated_quantity,purchased_cost,notes) VALUES(?,?,?,?,?,?) ON CONFLICT(order_id,material_id) DO UPDATE SET purchased_quantity=excluded.purchased_quantity,allocated_quantity=excluded.allocated_quantity,purchased_cost=excluded.purchased_cost,notes=excluded.notes", (int(order_id),int(material_id),*values,notes.strip()))


def record_order_payment(order_id: int, amount: float, payment_date: str, payment_type: str, method: str = "Bank transfer", reference: str = "", db_path: str | Path = DB_PATH) -> int:
    amount = round(float(amount),2)
    if amount <= 0 or payment_type not in {"Advance","Settlement","Refund"}:
        raise BusinessError("Payment amount and type are invalid.")
    with connect(db_path) as con:
        order = con.execute("SELECT * FROM distributor_orders WHERE id=?", (int(order_id),)).fetchone()
        if order is None:
            raise BusinessError("Order not found.")
        net_received = con.execute("SELECT COALESCE(SUM(CASE WHEN payment_type='Refund' THEN -amount ELSE amount END),0) FROM order_payments WHERE order_id=?", (int(order_id),)).fetchone()[0]
        if payment_type == "Refund":
            refunded = con.execute("SELECT COALESCE(SUM(amount),0) FROM order_payments WHERE order_id=? AND payment_type='Refund'", (int(order_id),)).fetchone()[0]
            if order["status"] != "Cancelled" or amount > order["cancellation_refund_due"] - refunded + .005:
                raise BusinessError("Refund exceeds the cancellation refund due or order is not cancelled.")
        elif order["status"] == "Cancelled" or amount > order["total_value"] - net_received + .005:
            raise BusinessError("Payment exceeds the order balance or order was cancelled.")
        cur = con.execute("INSERT INTO order_payments(order_id,payment_date,payment_type,amount,method,reference) VALUES(?,?,?,?,?,?)", (int(order_id),payment_date,payment_type,amount,method.strip(),reference.strip()))
        return int(cur.lastrowid)


def distributor_reliability(distributor_id: int, db_path: str | Path = DB_PATH, today: date | None = None) -> dict:
    today = today or date.today()
    with connect(db_path) as con:
        orders = con.execute("SELECT * FROM distributor_orders WHERE distributor_id=?", (int(distributor_id),)).fetchall()
        payments = con.execute("SELECT order_id,payment_type,amount,payment_date FROM order_payments WHERE order_id IN (SELECT id FROM distributor_orders WHERE distributor_id=?)", (int(distributor_id),)).fetchall()
    if not orders:
        return {"score":None,"completion":None,"on_time_payment":None,"cancellation_record":None,"explanation":"No order history yet."}
    by_order = {}
    for payment in payments:
        by_order.setdefault(payment["order_id"], []).append(dict(payment))
    total = len(orders)
    delivered = sum(order["status"] == "Delivered" for order in orders)
    cancelled = sum(order["status"] == "Cancelled" for order in orders)
    eligible = [order for order in orders if order["credit_due_date"] and date.fromisoformat(order["credit_due_date"]) <= today]
    timely = 0
    for order in eligible:
        net = sum(p["amount"] * (-1 if p["payment_type"] == "Refund" else 1) for p in by_order.get(order["id"], []))
        if order["status"] == "Delivered" and net >= order["total_value"] - .005:
            # A final receipt after the credit due date is still counted as late.
            final_date = max((p["payment_date"] for p in by_order.get(order["id"], []) if p["payment_type"] != "Refund"), default="9999-12-31")
            if final_date <= order["credit_due_date"]:
                timely += 1
    completion_pct = 100 * delivered / total
    on_time_pct = 100 * timely / len(eligible) if eligible else 100
    cancellation_pct = 100 * (total - cancelled) / total
    score = round(.5 * completion_pct + .35 * on_time_pct + .15 * cancellation_pct)
    return {"score":score,"completion":round(completion_pct,1),"on_time_payment":round(on_time_pct,1),"cancellation_record":round(cancellation_pct,1),"eligible_credit_orders":len(eligible),"explanation":"Score = 50% delivered-order share + 35% paid in full by the 60-day due date + 15% non-cancelled order share. Credit orders not yet due are excluded from payment timing."}


def save_inventory_quantity(material_id: int, quantity_on_hand: float, updated_on: str, notes: str = "", db_path: str | Path = DB_PATH) -> None:
    quantity = float(quantity_on_hand)
    if quantity < 0:
        raise BusinessError("Available inventory cannot be negative.")
    try:
        date.fromisoformat(updated_on)
    except ValueError as exc:
        raise BusinessError("Enter a valid inventory count date.") from exc
    with connect(db_path) as con:
        con.execute("INSERT INTO material_inventory(material_id,quantity_on_hand,updated_on,notes) VALUES(?,?,?,?) ON CONFLICT(material_id) DO UPDATE SET quantity_on_hand=excluded.quantity_on_hand,updated_on=excluded.updated_on,notes=excluded.notes", (int(material_id),quantity,updated_on,notes.strip()))


def save_inventory_batch(material_id: int, batch_number: str, quantity: float, received_date: str, expiry_date: str | None = None, notes: str = "", db_path: str | Path = DB_PATH) -> int:
    batch_number = batch_number.strip()
    quantity = float(quantity)
    if not batch_number or quantity <= 0:
        raise BusinessError("Batch number and a positive received quantity are required.")
    try:
        date.fromisoformat(received_date)
        if expiry_date:
            date.fromisoformat(expiry_date)
    except ValueError as exc:
        raise BusinessError("Enter valid received and expiry dates.") from exc
    with connect(db_path) as con:
        try:
            cur = con.execute("INSERT INTO inventory_batches(material_id,batch_number,quantity,received_date,expiry_date,notes) VALUES(?,?,?,?,?,?)", (int(material_id),batch_number,quantity,received_date,expiry_date or None,notes.strip()))
        except Exception as exc:
            if "UNIQUE constraint failed" in str(exc):
                raise BusinessError("That batch number already exists for this material.") from exc
            raise
        con.execute("INSERT INTO material_inventory(material_id,quantity_on_hand,updated_on,notes) VALUES(?,?,?,?) ON CONFLICT(material_id) DO UPDATE SET quantity_on_hand=material_inventory.quantity_on_hand+excluded.quantity_on_hand,updated_on=excluded.updated_on,notes=excluded.notes", (int(material_id),quantity,received_date,notes.strip() or "Batch received"))
        return int(cur.lastrowid)


def inventory_alerts(db_path: str | Path = DB_PATH, today: date | None = None, near_expiry_days: int = 60) -> dict:
    today = today or date.today()
    with connect(db_path) as con:
        stock = con.execute("SELECT m.id,m.name,m.unit,m.reorder_level,MAX(0,COALESCE(i.quantity_on_hand,0)-COALESCE((SELECT SUM(b.quantity) FROM inventory_batches b WHERE b.material_id=m.id AND b.expiry_date IS NOT NULL AND b.expiry_date<?),0)) available FROM raw_materials m LEFT JOIN material_inventory i ON i.material_id=m.id ORDER BY m.name", (today.isoformat(),)).fetchall()
        lots = con.execute("SELECT b.*,m.name material,m.unit FROM inventory_batches b JOIN raw_materials m ON m.id=b.material_id WHERE b.expiry_date IS NOT NULL AND b.expiry_date<=? ORDER BY b.expiry_date", ((today+timedelta(days=near_expiry_days)).isoformat(),)).fetchall()
    low_stock = [dict(row) for row in stock if float(row["available"]) < float(row["reorder_level"])]
    near_expiry = [dict(row) for row in lots if date.fromisoformat(row["expiry_date"]) >= today]
    expired = [dict(row) for row in lots if date.fromisoformat(row["expiry_date"]) < today]
    return {"low_stock":low_stock,"near_expiry":near_expiry,"expired":expired}


def get_large_order_alerts(db_path: str | Path = DB_PATH) -> list[dict]:
    """Flag high-value orders that still need explicit confirmation or advance review."""
    with connect(db_path) as con:
        setting = con.execute("SELECT setting_value FROM business_settings WHERE setting_key='large_order_threshold_inr'").fetchone()
        threshold = float(setting[0]) if setting else 250000.0
        orders = con.execute("""SELECT o.id,o.order_number,o.status,o.total_value,o.estimated_material_cost AS advance_required,d.name distributor,
            COALESCE(SUM(CASE WHEN p.payment_type='Refund' THEN -p.amount ELSE p.amount END),0) advance_received
            FROM distributor_orders o JOIN distributors d ON d.id=o.distributor_id
            LEFT JOIN order_payments p ON p.order_id=o.id
            WHERE o.status IN ('Pending','Confirmed','In Production') GROUP BY o.id HAVING o.total_value>=?
            ORDER BY o.total_value DESC""", (threshold,)).fetchall()
    alerts = []
    for order in orders:
        reasons = []
        if order["status"] == "Pending":
            reasons.append("Awaiting explicit confirmation")
        if order["advance_received"] + .005 < order["advance_required"]:
            reasons.append(f"Advance {order['advance_received']:.2f} is below required {order['advance_required']:.2f}")
        elif order["status"] == "Pending":
            reasons.append("Full raw-material amount received; a person must verify it before production confirmation")
        if reasons:
            alerts.append({**dict(order),"threshold":threshold,"reasons":reasons})
    return alerts


def get_production_plan(db_path: str | Path = DB_PATH) -> dict:
    """Summarize confirmed commitments against stock; never changes order or inventory."""
    with connect(db_path) as con:
        setting = con.execute("SELECT setting_value FROM business_settings WHERE setting_key='large_order_threshold_inr'").fetchone()
        threshold = float(setting[0]) if setting else 250000.0
        orders = con.execute("""SELECT o.id,o.order_number,o.status,o.total_value,o.estimated_material_cost AS advance_required,d.id distributor_id,d.name distributor,
            COALESCE(SUM(CASE WHEN p.payment_type='Refund' THEN -p.amount ELSE p.amount END),0) advance_received,
            o.advance_verified
            FROM distributor_orders o JOIN distributors d ON d.id=o.distributor_id
            LEFT JOIN order_payments p ON p.order_id=o.id
            WHERE o.status IN ('Confirmed','In Production') AND o.advance_verified=1 GROUP BY o.id
            HAVING COALESCE(SUM(CASE WHEN p.payment_type='Refund' THEN -p.amount ELSE p.amount END),0)+.005>=o.estimated_material_cost
            ORDER BY o.order_date,o.order_number""").fetchall()
        material_rows = con.execute("SELECT m.id,m.name,m.unit,m.reorder_level,MAX(0,COALESCE(i.quantity_on_hand,0)-COALESCE((SELECT SUM(b.quantity) FROM inventory_batches b WHERE b.material_id=m.id AND b.expiry_date IS NOT NULL AND b.expiry_date<?),0)) available,i.updated_on FROM raw_materials m LEFT JOIN material_inventory i ON i.material_id=m.id ORDER BY m.name", (date.today().isoformat(),)).fetchall()
    included = []
    excluded = []
    demand = {}
    for order in orders:
        is_large = order["total_value"] >= threshold
        if is_large and order["advance_received"] + .005 < order["advance_required"]:
            excluded.append({"order_number":order["order_number"],"distributor":order["distributor"],"reason":"Large order has not met its configured advance requirement; review before production."})
            continue
        with connect(db_path) as con:
            lines = con.execute("SELECT product_name,quantity FROM distributor_order_items WHERE order_id=?", (order["id"],)).fetchall()
            prior = con.execute("SELECT COUNT(*) total,SUM(CASE WHEN status='Cancelled' THEN 1 ELSE 0 END) cancelled FROM distributor_orders WHERE distributor_id=? AND id<>?", (order["distributor_id"],order["id"])).fetchone()
        previous_cancel_rate = (prior["cancelled"] or 0) / prior["total"] if prior["total"] else 0
        risk = "Review cancellation history" if previous_cancel_rate >= .2 else "No elevated cancellation signal"
        product_summary = "; ".join(f"{line['product_name']} × {line['quantity']:,.0f}" for line in lines)
        included.append({"order_number":order["order_number"],"distributor":order["distributor"],"products_and_quantities":product_summary,"status":order["status"],"total_value":order["total_value"],"advance_received":order["advance_received"],"previous_cancellation_rate":round(previous_cancel_rate*100,1),"review_note":risk})
        for line in lines:
            with connect(db_path) as con:
                requirements = con.execute("SELECT material_id,quantity_per_unit FROM product_material_requirements WHERE product_name=? COLLATE NOCASE", (line["product_name"],)).fetchall()
            for requirement in requirements:
                material_id = requirement["material_id"]
                demand[material_id] = demand.get(material_id,0) + requirement["quantity_per_unit"] * line["quantity"]
    materials = []
    for item in material_rows:
        required = demand.get(item["id"],0)
        shortage = max(0, required - item["available"])
        materials.append({"material":item["name"],"unit":item["unit"],"required_for_confirmed_orders":round(required,3),"available_inventory":item["available"],"shortage":round(shortage,3),"reorder_level":item["reorder_level"],"stock_status":"Short for commitments" if shortage > 0 else ("Below reorder level" if item["available"] < item["reorder_level"] else "Covered")})
    return {"orders":included,"excluded_orders":excluded,"materials":materials,"large_order_threshold":threshold,"note":"Planning aid only. A person reviews cancellations, materials, quality, and schedule before production is released."}


EXPENSE_CATEGORIES = ["Raw materials", "Packaging", "Printing", "Employee salaries", "Electricity", "Manufacturing", "Transportation", "Utilities", "Other"]


def save_expense(expense_date: str, category: str, description: str, amount: float, db_path: str | Path = DB_PATH, is_demo: bool = False) -> int:
    try:
        date.fromisoformat(expense_date)
    except ValueError as exc:
        raise BusinessError("Enter a valid expense date.") from exc
    amount = round(float(amount),2)
    if category not in EXPENSE_CATEGORIES or not description.strip() or amount <= 0:
        raise BusinessError("Choose an expense category, add a description, and enter an amount greater than zero.")
    with connect(db_path) as con:
        cur = con.execute("INSERT INTO expenses(expense_date,category,description,amount,is_demo) VALUES(?,?,?,?,?)", (expense_date,category,description.strip(),amount,int(bool(is_demo))))
        return int(cur.lastrowid)


def save_budget(period_type: str, period_key: str, category: str, amount: float, notes: str = "", db_path: str | Path = DB_PATH) -> None:
    try:
        if period_type == "Monthly":
            if len(period_key) != 7 or period_key[4] != "-":
                raise ValueError
            date.fromisoformat(period_key + "-01")
        elif period_type == "Yearly":
            if len(period_key) != 4 or not period_key.isdigit():
                raise ValueError
        else:
            raise ValueError
    except ValueError as exc:
        raise BusinessError("Use a valid monthly YYYY-MM or yearly YYYY budget period.") from exc
    amount = round(float(amount),2)
    if category not in EXPENSE_CATEGORIES or amount < 0:
        raise BusinessError("Choose a valid category and a non-negative budget amount.")
    with connect(db_path) as con:
        con.execute("INSERT INTO budgets(period_type,period_key,category,amount,notes) VALUES(?,?,?,?,?) ON CONFLICT(period_type,period_key,category) DO UPDATE SET amount=excluded.amount,notes=excluded.notes", (period_type,period_key,category,amount,notes.strip()))
