"""Streamlit entry point for the Smart Business Management System."""

from datetime import date, timedelta
from pathlib import Path

import pandas as pd
import plotly.express as px
import streamlit as st

from business import (BusinessError, delete_supplier, extract_invoice_pdf, record_supplier_payment,
                      cancel_distributor_order, create_distributor_order, distributor_reliability,
                      estimate_product_material_cost, EXPENSE_CATEGORIES, recommend_suppliers, record_order_payment,
                      save_distributor, save_invoice, save_product_requirement, save_raw_material,
                      save_expense, save_budget, save_supplier, save_supplier_quote, set_business_setting, set_order_status,
                      save_inventory_quantity, get_production_plan, get_large_order_alerts, format_inr)
from database import DB_PATH, clear_business_data, connect, initialize_database, query_df

FAVICON_PATH = Path(__file__).resolve().parent / "assets" / "minvit_pharma_favicon.svg"

st.set_page_config(
    page_title="Minvit Pharma",
    page_icon=str(FAVICON_PATH),
    layout="wide",
)
initialize_database()


def clear_all_records():
    """Clear and verify every business table before reporting completion."""
    try:
        cleared = clear_business_data()
        if sum(cleared.values()) != 0:
            raise RuntimeError("Database verification found records remaining.")
        st.session_state["demo_reset_feedback"] = ("success", f"Database cleared. Verified 0 records across {len(cleared)} application tables. The Overview dashboard has been refreshed.")
    except Exception as exc:
        st.session_state["demo_reset_feedback"] = ("error", f"Could not clear the database: {exc}")
    st.session_state["navigation_page"] = "Overview"


st.markdown("""
<style>
.stApp {background:#f5f7f6;color:#18332f}
[data-testid="stSidebar"] {background:#102f2b}
[data-testid="stSidebar"] * {color:#f2f7f4}
[data-testid="stMetric"] {background:white;padding:18px;border:1px solid #e3ebe7;border-radius:12px}
div.block-container {padding-top:1.6rem;max-width:1500px}
</style>
""", unsafe_allow_html=True)

brand_icon, brand_name = st.sidebar.columns([1, 5], vertical_alignment="center", gap="small")
brand_icon.image(str(FAVICON_PATH), width=36)
brand_name.markdown("<div style='font-size:1.35rem;font-weight:700;line-height:1.1'>Minvit Pharma</div>", unsafe_allow_html=True)
st.sidebar.caption("Supplement Manufacturing & Business Operations")
page = st.sidebar.radio("Navigation", ["Overview", "Suppliers", "Invoices & payments", "Procurement", "Distributors & orders", "Expenses & budgets"], key="navigation_page")
st.sidebar.divider()
st.sidebar.caption("Milestone 1 · Supplier finance")
with st.sidebar.expander("Database reset"):
    st.caption("This permanently deletes all suppliers, invoices, payments, materials, orders, inventory, expenses, budgets, and saved policies. No demo records will be inserted.")
    confirm_reset = st.checkbox("I understand this permanently deletes all local records", key="confirm_database_clear")
    st.button("Clear all database records", disabled=not confirm_reset, on_click=clear_all_records)


money = format_inr


def money_columns(frame, columns):
    result = frame.copy()
    for column in columns:
        if column in result.columns:
            result[column] = result[column].map(money)
    return result


def format_inr_axis(figure, values):
    numbers = [float(value) for value in values if pd.notna(value)]
    maximum = max(numbers, default=0)
    ticks = [maximum * index / 4 for index in range(5)] if maximum > 0 else [0]
    figure.update_yaxes(tickmode="array", tickvals=ticks, ticktext=[money(value, 0) for value in ticks])
    return figure


def invoice_frame(search="", status_filter="All"):
    df = query_df("""
        SELECT i.id, s.name AS supplier, i.invoice_number, i.invoice_date, i.due_date,
               i.material, i.quantity, i.unit_price, i.total_amount, i.is_demo,
               COALESCE(SUM(p.amount),0) AS paid,
               i.total_amount-COALESCE(SUM(p.amount),0) AS outstanding
        FROM invoices i JOIN suppliers s ON s.id=i.supplier_id
        LEFT JOIN supplier_payments p ON p.invoice_id=i.id
        GROUP BY i.id ORDER BY i.invoice_date DESC, i.id DESC
    """)
    if not df.empty:
        df["record_type"] = df.is_demo.map({1: "Sample data", 0: "Business record"})
        df["status"] = df.apply(lambda row: "Paid" if row.paid >= row.total_amount - .005 else ("Partially paid" if row.paid > 0 else ("Overdue" if row.due_date and row.due_date < date.today().isoformat() else "Pending")), axis=1)
        if search:
            mask = df.astype(str).apply(lambda c: c.str.contains(search, case=False, na=False)).any(axis=1)
            df = df[mask]
        if status_filter != "All":
            df = df[df.status == status_filter]
    return df


if page == "Overview":
    st.title("Minvit Pharma overview")
    reset_feedback = st.session_state.pop("demo_reset_feedback", None)
    if reset_feedback:
        level, message = reset_feedback
        if level == "success":
            st.success(message)
        else:
            st.error(message)
    st.caption("Manufacturing and distributing zinc, iron and multivitamin tablets, protein powders, children's vitamin syrups and liquid nutritional supplements for animals.")
    all_invoices = invoice_frame()
    supplier_count = int(query_df("SELECT COUNT(*) n FROM suppliers").iloc[0, 0])
    total = float(all_invoices.total_amount.sum()) if not all_invoices.empty else 0
    paid = float(all_invoices.paid.sum()) if not all_invoices.empty else 0
    overdue = float(all_invoices.loc[all_invoices.status == "Overdue", "outstanding"].sum()) if not all_invoices.empty else 0
    cols = st.columns(4)
    cols[0].metric("Procurement spend", money(total))
    cols[1].metric("Supplier invoices", f"{len(all_invoices):,}")
    cols[2].metric("Outstanding", money(total - paid))
    cols[3].metric("Overdue", money(overdue))
    counts = all_invoices.status.value_counts().to_dict() if not all_invoices.empty else {}
    st.caption(f"Paid: {counts.get('Paid', 0)} · Partially paid: {counts.get('Partially paid', 0)} · Pending: {counts.get('Pending', 0)} · Overdue: {counts.get('Overdue', 0)}")
    month_key = date.today().strftime("%Y-%m")
    year_key = date.today().strftime("%Y")
    monthly_expenses = float(query_df("SELECT COALESCE(SUM(amount),0) FROM expenses WHERE substr(expense_date,1,7)=?", (month_key,)).iloc[0,0])
    yearly_expenses = float(query_df("SELECT COALESCE(SUM(amount),0) FROM expenses WHERE substr(expense_date,1,4)=?", (year_key,)).iloc[0,0])
    month_budget = float(query_df("SELECT COALESCE(SUM(amount),0) FROM budgets WHERE period_type='Monthly' AND period_key=?", (month_key,)).iloc[0,0])
    distributor_orders_total = float(query_df("SELECT COALESCE(SUM(total_value),0) FROM distributor_orders WHERE status!='Cancelled'").iloc[0,0])
    distributor_outstanding = float(query_df("""SELECT COALESCE(SUM(o.total_value-COALESCE(p.net_paid,0)),0) FROM distributor_orders o
        LEFT JOIN (SELECT order_id,SUM(CASE WHEN payment_type='Refund' THEN -amount ELSE amount END) net_paid FROM order_payments GROUP BY order_id) p ON p.order_id=o.id
        WHERE o.status!='Cancelled'""").iloc[0,0])
    cols = st.columns(5)
    cols[0].metric("Distributor order value", money(distributor_orders_total))
    cols[1].metric("Distributor outstanding", money(distributor_outstanding))
    cols[2].metric("Expenses this month", money(monthly_expenses))
    cols[3].metric("Expenses this year", money(yearly_expenses))
    cols[4].metric("Active suppliers", supplier_count)
    if month_budget > 0:
        st.progress(min(monthly_expenses / month_budget, 1.0), text=f"Monthly budget used: {monthly_expenses / month_budget:.0%} · {money(monthly_expenses)} of {money(month_budget)}")
        if monthly_expenses > month_budget:
            st.warning(f"Monthly budget overspent by {money(monthly_expenses - month_budget)}.")
    else:
        st.progress(0.0, text="Monthly budget used: 0% · ₹0.00 of ₹0.00 (no monthly budget set)")
    st.subheader("Recent transactions")
    recent = query_df("""SELECT invoice_date AS date,'Supplier invoice' AS type,s.name||' · '||i.invoice_number AS description,i.total_amount AS amount FROM invoices i JOIN suppliers s ON s.id=i.supplier_id
        UNION ALL SELECT expense_date,'Expense',CASE WHEN is_demo=1 THEN '[Sample data] ' ELSE '' END||category||' · '||description,amount FROM expenses
        UNION ALL SELECT payment_date,'Distributor payment',o.order_number||' · '||payment_type,CASE WHEN payment_type='Refund' THEN -amount ELSE amount END FROM order_payments p JOIN distributor_orders o ON o.id=p.order_id
        ORDER BY date DESC LIMIT 12""")
    st.dataframe(money_columns(recent, ["amount"]), hide_index=True, width="stretch")

elif page == "Suppliers":
    st.title("Suppliers")
    st.caption("Maintain supplier contacts and review purchasing history.")
    suppliers = query_df("SELECT * FROM suppliers ORDER BY name")
    tab_view, tab_add, tab_edit = st.tabs(["Directory & history", "Add supplier", "Edit or delete"])
    with tab_view:
        term = st.text_input("Search suppliers", placeholder="Name, material, contact…")
        shown = suppliers
        if term and not suppliers.empty:
            shown = suppliers[suppliers.astype(str).apply(lambda c: c.str.contains(term, case=False, na=False)).any(axis=1)]
        directory = shown.copy()
        if not directory.empty:
            directory["record_type"] = directory["notes"].apply(lambda note: "Sample data" if "demonstration sample supplier" in str(note).lower() else "Business record")
            directory = directory[["name","contact_person","email","phone","address","materials","record_type"]]
        st.dataframe(directory, hide_index=True, width="stretch")
        if not shown.empty:
            selected = st.selectbox("Supplier purchase history", shown.id.tolist(), format_func=lambda sid: shown.loc[shown.id == sid, "name"].iloc[0])
            history = query_df("SELECT invoice_number,invoice_date,material,quantity,total_amount FROM invoices WHERE supplier_id=? ORDER BY invoice_date DESC", (int(selected),))
            st.dataframe(money_columns(history, ["total_amount"]), hide_index=True, width="stretch")
            st.metric("Supplier expenditure", money(history.total_amount.sum() if not history.empty else 0))
    with tab_add:
        with st.form("supplier_add", clear_on_submit=True):
            name = st.text_input("Supplier name *")
            contact = st.text_input("Contact person")
            email = st.text_input("Email")
            phone = st.text_input("Phone")
            materials = st.text_area("Materials supplied", placeholder="Separate materials with commas")
            address = st.text_area("Address")
            notes = st.text_area("Notes")
            submitted = st.form_submit_button("Add supplier", type="primary")
        if submitted:
            try:
                save_supplier(dict(name=name, contact_person=contact, email=email, phone=phone, materials=materials, address=address, notes=notes))
                st.success("Supplier added.")
                st.rerun()
            except (BusinessError, ValueError) as exc:
                st.error(str(exc))
    with tab_edit:
        if suppliers.empty:
            st.info("Add a supplier to edit its details.")
        else:
            sid = st.selectbox("Choose supplier", suppliers.id.tolist(), format_func=lambda value: suppliers.loc[suppliers.id == value, "name"].iloc[0], key="edit_supplier_id")
            row = suppliers.loc[suppliers.id == sid].iloc[0]
            with st.form("supplier_edit"):
                name = st.text_input("Supplier name *", row.name)
                contact = st.text_input("Contact person", row.contact_person)
                email = st.text_input("Email", row.email)
                phone = st.text_input("Phone", row.phone)
                materials = st.text_area("Materials supplied", row.materials)
                address = st.text_area("Address", row.address)
                notes = st.text_area("Notes", row.notes)
                save = st.form_submit_button("Save changes", type="primary")
            if save:
                try:
                    save_supplier(dict(name=name, contact_person=contact, email=email, phone=phone, materials=materials, address=address, notes=notes), int(sid))
                    st.success("Supplier updated.")
                    st.rerun()
                except (BusinessError, ValueError) as exc:
                    st.error(str(exc))
            if st.button("Delete supplier", key="delete_supplier"):
                try:
                    delete_supplier(int(sid))
                    st.success("Supplier deleted.")
                    st.rerun()
                except BusinessError as exc:
                    st.error(str(exc))

elif page == "Invoices & payments":
    st.title("Invoices & payments")
    st.caption("Review supplier invoices, verify PDF suggestions, and record full or partial payments.")
    tab_list, tab_new, tab_payment, tab_history = st.tabs(["Invoice register", "Add invoice", "Record payment", "Payment history"])
    with tab_list:
        c1, c2 = st.columns([2,1])
        search = c1.text_input("Search invoices", placeholder="Supplier, invoice number, material…")
        status = c2.selectbox("Status", ["All","Pending","Partially paid","Paid","Overdue"])
        invoices = invoice_frame(search, status)
        invoice_columns = ["supplier","invoice_number","invoice_date","due_date","material","quantity","unit_price","total_amount","paid","outstanding","status","record_type"]
        st.dataframe(money_columns(invoices[invoice_columns] if not invoices.empty else invoices, ["unit_price","total_amount","paid","outstanding"]), hide_index=True, width="stretch")
        if not invoices.empty:
            chosen = st.selectbox("Invoice details", invoices.id.tolist(), format_func=lambda x: f"{invoices.loc[invoices.id==x,'supplier'].iloc[0]} · {invoices.loc[invoices.id==x,'invoice_number'].iloc[0]}")
            detail = invoices.loc[invoices.id == chosen].iloc[0]
            st.info(f"{detail.material} · {detail.quantity:g} × {money(detail.unit_price)} = {money(detail.total_amount)} · Paid {money(detail.paid)} · Outstanding {money(detail.outstanding)}")
    with tab_new:
        suppliers = query_df("SELECT id,name FROM suppliers ORDER BY name")
        if suppliers.empty:
            st.info("Add a supplier before entering an invoice.")
        else:
            st.markdown("**Optional PDF extraction** — extracted values are suggestions. Review and correct them before saving.")
            upload = st.file_uploader("Upload supplier invoice PDF", type=["pdf"])
            suggested = {}
            if upload:
                try:
                    suggested = extract_invoice_pdf(upload.getvalue())
                    st.text_area("Extracted PDF text", suggested["text"], height=120)
                    if suggested["invoice_number"]:
                        st.success(f"Suggested invoice number: {suggested['invoice_number']} · Date: {suggested['invoice_date']}")
                    else:
                        st.warning("No invoice number was recognized. Enter the details below.")
                except BusinessError as exc:
                    st.error(str(exc))
            with st.form("invoice_add"):
                supplier_id = st.selectbox("Supplier *", suppliers.id.tolist(), format_func=lambda value: suppliers.loc[suppliers.id == value, "name"].iloc[0])
                number = st.text_input("Invoice number *", suggested.get("invoice_number", ""))
                invoice_date = st.date_input("Invoice date", value=date.fromisoformat(suggested["invoice_date"]) if suggested.get("invoice_date") else date.today())
                due_date = st.date_input("Due date", value=date.today() + timedelta(days=30))
                material = st.text_input("Material *")
                quantity = st.number_input("Quantity", min_value=0.001, value=1.0, step=1.0)
                unit_price = st.number_input("Unit price (₹)", min_value=0.0, value=0.0, step=1.0, format="%.2f")
                st.caption(f"Invoice total: {money(quantity * unit_price)}")
                submit = st.form_submit_button("Save invoice", type="primary")
            if submit:
                try:
                    save_invoice(dict(supplier_id=supplier_id, invoice_number=number, invoice_date=invoice_date.isoformat(), due_date=due_date.isoformat(), material=material, quantity=quantity, unit_price=unit_price, pdf_filename=upload.name if upload else ""))
                    st.success("Invoice saved.")
                    st.rerun()
                except (BusinessError, ValueError) as exc:
                    st.error(str(exc))
    with tab_payment:
        outstanding = query_df("SELECT i.id,s.name supplier,i.invoice_number,i.total_amount-COALESCE(SUM(p.amount),0) balance FROM invoices i JOIN suppliers s ON s.id=i.supplier_id LEFT JOIN supplier_payments p ON p.invoice_id=i.id GROUP BY i.id HAVING balance > 0 ORDER BY i.due_date")
        if outstanding.empty:
            st.info("There are no outstanding supplier invoices.")
        else:
            with st.form("payment_add"):
                invoice_id = st.selectbox("Invoice", outstanding.id.tolist(), format_func=lambda value: f"{outstanding.loc[outstanding.id==value,'supplier'].iloc[0]} · {outstanding.loc[outstanding.id==value,'invoice_number'].iloc[0]} · due {money(outstanding.loc[outstanding.id==value,'balance'].iloc[0])}")
                balance = float(outstanding.loc[outstanding.id == invoice_id, "balance"].iloc[0])
                st.caption(f"Current outstanding: {money(balance)}")
                amount = st.number_input("Payment amount (₹)", min_value=0.01, max_value=max(balance, 0.01), value=min(balance, max(balance, 0.01)), step=100.0, format="%.2f")
                payment_date = st.date_input("Payment date", value=date.today())
                method = st.selectbox("Method", ["Bank transfer","Credit card","Cash","Cheque","Other"])
                reference = st.text_input("Reference")
                notes = st.text_input("Notes")
                submit = st.form_submit_button("Record payment", type="primary")
            if submit:
                try:
                    record_supplier_payment(int(invoice_id), amount, payment_date.isoformat(), method, reference, notes)
                    st.success("Payment recorded.")
                    st.rerun()
                except (BusinessError, ValueError) as exc:
                    st.error(str(exc))
    with tab_history:
        history = query_df("SELECT p.payment_date,s.name supplier,i.invoice_number,p.amount,p.method,p.reference,p.notes,CASE WHEN i.is_demo=1 THEN 'Sample data' ELSE 'Business record' END AS record_type FROM supplier_payments p JOIN invoices i ON i.id=p.invoice_id JOIN suppliers s ON s.id=i.supplier_id ORDER BY p.payment_date DESC,p.id DESC")
        st.dataframe(money_columns(history, ["amount"]), hide_index=True, width="stretch")

elif page == "Procurement":
    st.title("Smart procurement")
    st.caption("Compare supplier quotes with a visible balance of cost, quality, delivery, and freight.")
    materials = query_df("SELECT * FROM raw_materials ORDER BY name")
    suppliers = query_df("SELECT id,name FROM suppliers ORDER BY name")
    tab_material, tab_quotes, tab_compare, tab_recipe = st.tabs(["Raw materials", "Add supplier quote", "Compare suppliers", "Product requirements"])
    with tab_material:
        left, right = st.columns([1, 1.5])
        with left:
            with st.form("raw_material_add", clear_on_submit=True):
                name = st.text_input("Material name *")
                unit = st.text_input("Unit", "kg")
                reorder = st.number_input("Reorder level", min_value=0.0, value=0.0, step=1.0)
                notes = st.text_area("Notes")
                submit = st.form_submit_button("Add material", type="primary")
            if submit:
                try:
                    save_raw_material(name, unit, reorder, notes)
                    st.success("Raw material added.")
                    st.rerun()
                except BusinessError as exc:
                    st.error(str(exc))
        with right:
            if not materials.empty:
                materials["record_type"] = materials.is_demo.map({1: "Sample data", 0: "Business record"})
            st.dataframe(materials[["name","unit","reorder_level","notes","record_type"]] if not materials.empty else materials, hide_index=True, width="stretch")
    with tab_quotes:
        if suppliers.empty or materials.empty:
            st.info("Add at least one supplier and one raw material before recording quotes.")
        else:
            with st.form("supplier_quote"):
                supplier_id = st.selectbox("Supplier", suppliers.id.tolist(), format_func=lambda value: suppliers.loc[suppliers.id == value, "name"].iloc[0])
                material_id = st.selectbox("Material", materials.id.tolist(), format_func=lambda value: materials.loc[materials.id == value, "name"].iloc[0])
                quoted_on = st.date_input("Quote date", date.today())
                c1, c2, c3 = st.columns(3)
                price = c1.number_input("Unit price (₹)", min_value=0.0, value=0.0, step=1.0)
                quote_quantity = c2.number_input("Quoted quantity", min_value=.001, value=1.0, step=1.0)
                discount = c3.number_input("Bulk discount (%)", min_value=0.0, max_value=100.0, value=0.0, step=.5)
                c4, c5, c6 = st.columns(3)
                quality = c4.slider("Quality rating", min_value=1.0, max_value=5.0, value=3.0, step=.1)
                delivery = c5.number_input("Delivery days", min_value=0, value=7, step=1)
                transport = c6.number_input("Transport total (₹)", min_value=0.0, value=0.0, step=100.0)
                notes = st.text_input("Quote notes")
                submit = st.form_submit_button("Save quote", type="primary")
            if submit:
                try:
                    save_supplier_quote(dict(supplier_id=supplier_id, material_id=material_id, quoted_on=quoted_on.isoformat(), unit_price=price, quote_quantity=quote_quantity, discount_percent=discount, quality_rating=quality, delivery_days=delivery, transport_cost=transport, notes=notes))
                    st.success("Supplier quote saved.")
                    st.rerun()
                except BusinessError as exc:
                    st.error(str(exc))
    with tab_compare:
        if materials.empty:
            st.info("Add raw materials and supplier quotes to compare purchasing options.")
        else:
            material_id = st.selectbox("Material to compare", materials.id.tolist(), format_func=lambda value: materials.loc[materials.id == value, "name"].iloc[0], key="compare_material")
            offers = recommend_suppliers(int(material_id))
            if not offers:
                st.info("No quotes have been recorded for this material yet.")
            else:
                st.caption("Recommendation is a decision aid, not an automatic supplier choice. Newest quote per supplier is used.")
                best = offers[0]
                st.success(f"Highest balanced score: {best['supplier']} · {best['score']}/100")
                st.caption(best["score_explanation"])
                quote_df = pd.DataFrame(offers)
                quote_columns = ["supplier","quoted_on","unit_price","discount_percent","landed_unit_cost","quality_rating","delivery_days","transport_cost","score"]
                st.dataframe(money_columns(quote_df[quote_columns], ["unit_price","landed_unit_cost","transport_cost"]), hide_index=True, width="stretch")
                cheapest = min(offers, key=lambda item: item["landed_unit_cost"])
                st.info(f"Lowest estimated landed unit cost is {cheapest['supplier']} at {money(cheapest['landed_unit_cost'])}; the balanced score also weighs quality, delivery speed, and transport.")
    with tab_recipe:
        if materials.empty:
            st.info("Create raw materials before configuring product requirements.")
        else:
            with st.form("product_requirement"):
                product_name = st.text_input("Product name")
                material_id = st.selectbox("Required material", materials.id.tolist(), format_func=lambda value: materials.loc[materials.id == value, "name"].iloc[0])
                amount = st.number_input("Material quantity per product unit", min_value=.0001, value=.01, format="%.4f")
                submit = st.form_submit_button("Save requirement", type="primary")
            if submit:
                try:
                    save_product_requirement(product_name, int(material_id), amount)
                    st.success("Product material requirement saved.")
                except BusinessError as exc:
                    st.error(str(exc))
            reqs = query_df("SELECT r.product_name,m.name material,m.unit,r.quantity_per_unit FROM product_material_requirements r JOIN raw_materials m ON m.id=r.material_id ORDER BY r.product_name,m.name")
            st.dataframe(reqs, hide_index=True, width="stretch")

elif page == "Distributors & orders":
    st.title("Distributors & orders")
    st.caption("Manage customer accounts, production commitments, advances, and the 60-day credit window.")
    tab_distributors, tab_orders, tab_production, tab_policy = st.tabs(["Distributors", "Orders & payments", "Production planning", "Order policies"])
    distributors = query_df("SELECT * FROM distributors ORDER BY name")
    with tab_distributors:
        left, right = st.columns([1,1.5])
        with left:
            with st.form("distributor_add", clear_on_submit=True):
                name = st.text_input("Distributor name *")
                contact = st.text_input("Contact person")
                email = st.text_input("Email")
                phone = st.text_input("Phone")
                address = st.text_area("Address")
                notes = st.text_area("Notes")
                submit = st.form_submit_button("Add distributor", type="primary")
            if submit:
                try:
                    save_distributor(dict(name=name, contact_person=contact, email=email, phone=phone, address=address, notes=notes))
                    st.success("Distributor added.")
                    st.rerun()
                except BusinessError as exc:
                    st.error(str(exc))
        with right:
            if distributors.empty:
                st.info("Add a distributor to begin tracking orders and payment reliability.")
            else:
                distributor_rows = []
                for _, row in distributors.iterrows():
                    performance = distributor_reliability(int(row.id))
                    distributor_rows.append({"Distributor":row["name"],"Contact":row["contact_person"],"Email":row["email"],"Phone":row["phone"],"Address":row["address"],"Record type":"Fictional sample data" if row["is_demo"] else "Business record","Orders":int(query_df("SELECT COUNT(*) FROM distributor_orders WHERE distributor_id=?", (int(row.id),)).iloc[0,0]),"Reliability score":performance["score"] if performance["score"] is not None else "No history"})
                st.dataframe(pd.DataFrame(distributor_rows), hide_index=True, width="stretch")
                selected = st.selectbox("Performance details", distributors.id.tolist(), format_func=lambda value: distributors.loc[distributors.id == value, "name"].iloc[0])
                performance = distributor_reliability(int(selected))
                if performance["score"] is not None:
                    st.metric("Explainable reliability score", f"{performance['score']}/100")
                    st.caption(performance["explanation"])
                    a,b,c = st.columns(3)
                    a.metric("Delivered orders", f"{performance['completion']}%")
                    b.metric("Paid by credit due", f"{performance['on_time_payment']}%", help=f"Based on {performance['eligible_credit_orders']} credit orders whose due date has passed")
                    c.metric("Not cancelled", f"{performance['cancellation_record']}%")
                history = query_df("SELECT order_number,order_date,status,total_value,credit_due_date FROM distributor_orders WHERE distributor_id=? ORDER BY order_date DESC", (int(selected),))
                st.dataframe(money_columns(history, ["total_value"]), hide_index=True, width="stretch")
                with st.expander("Edit distributor details"):
                    current = distributors.loc[distributors.id == selected].iloc[0]
                    with st.form("distributor_edit"):
                        edit_name = st.text_input("Distributor name", current["name"])
                        edit_contact = st.text_input("Contact person", current["contact_person"])
                        edit_email = st.text_input("Email", current["email"])
                        edit_phone = st.text_input("Phone", current["phone"])
                        edit_address = st.text_area("Address", current["address"])
                        edit_notes = st.text_area("Notes", current["notes"])
                        edit_submit = st.form_submit_button("Save distributor changes", type="primary")
                    if edit_submit:
                        try:
                            save_distributor(dict(name=edit_name, contact_person=edit_contact, email=edit_email, phone=edit_phone, address=edit_address, notes=edit_notes), distributor_id=int(selected))
                            st.success("Distributor updated.")
                            st.rerun()
                        except BusinessError as exc:
                            st.error(str(exc))
    with tab_orders:
        products = query_df("SELECT DISTINCT product_name FROM product_material_requirements ORDER BY product_name")
        if distributors.empty:
            st.info("Add a distributor before creating orders.")
        elif products.empty:
            st.info("Configure product material requirements and supplier quotes in Procurement first.")
        else:
            st.subheader("Create distributor order")
            selected_products = st.multiselect("Products in this order", products.product_name.tolist())
            if selected_products:
                with st.form("order_create"):
                    distributor_id = st.selectbox("Distributor", distributors.id.tolist(), format_func=lambda value: distributors.loc[distributors.id == value, "name"].iloc[0])
                    c1,c2 = st.columns(2)
                    order_number = c1.text_input("Order number")
                    order_date = c2.date_input("Order date", date.today())
                    items = []
                    for index, product in enumerate(selected_products):
                        st.markdown(f"**{product}**")
                        q,p = st.columns(2)
                        qty = q.number_input(f"Quantity · {product}", min_value=1.0, value=1.0, step=1.0, key=f"order_qty_{index}")
                        price = p.number_input(f"Sale price per unit · {product} (₹)", min_value=0.0, value=0.0, step=10.0, key=f"order_price_{index}")
                        items.append({"product_name":product,"quantity":qty,"unit_price":price})
                    submit = st.form_submit_button("Create order", type="primary")
                if submit:
                    try:
                        order_id, total, advance = create_distributor_order(int(distributor_id), order_number, order_date.isoformat(), items)
                        st.success(f"Order created · Value {money(total)} · Required advance {money(advance)} (based on estimated raw material cost and current policy).")
                    except BusinessError as exc:
                        st.error(str(exc))
        orders = query_df("""SELECT o.id,o.order_number,d.name distributor,o.order_date,o.status,o.delivered_date,o.credit_due_date,o.total_value,o.estimated_material_cost,o.advance_required,
            COALESCE(SUM(CASE WHEN p.payment_type='Refund' THEN -p.amount ELSE p.amount END),0) AS net_received
            FROM distributor_orders o JOIN distributors d ON d.id=o.distributor_id LEFT JOIN order_payments p ON p.order_id=o.id GROUP BY o.id ORDER BY o.order_date DESC""")
        if not orders.empty:
            orders["balance"] = (orders.total_value - orders.net_received).clip(lower=0)
            orders["credit status"] = orders.apply(lambda r: "Cancelled" if r.status == "Cancelled" else ("Overdue" if r.status == "Delivered" and r.credit_due_date and r.credit_due_date < date.today().isoformat() and r.balance > .005 else ("Due in 60 days" if r.status == "Delivered" else "Not delivered")), axis=1)
            st.subheader("Order register")
            order_columns = ["order_number","distributor","order_date","status","delivered_date","credit_due_date","total_value","estimated_material_cost","advance_required","net_received","balance","credit status"]
            st.dataframe(money_columns(orders[order_columns], ["total_value","estimated_material_cost","advance_required","net_received","balance"]), hide_index=True, width="stretch")
            st.subheader("Update an order")
            order_id = st.selectbox("Order", orders.id.tolist(), format_func=lambda value: f"{orders.loc[orders.id==value,'order_number'].iloc[0]} · {orders.loc[orders.id==value,'distributor'].iloc[0]}")
            selected_order = orders.loc[orders.id == order_id].iloc[0]
            if selected_order.status != "Cancelled":
                c1,c2,c3 = st.columns(3)
                new_status = c1.selectbox("Status", ["Pending","Confirmed","In Production","Delivered"], index=["Pending","Confirmed","In Production","Delivered"].index(selected_order.status) if selected_order.status in ["Pending","Confirmed","In Production","Delivered"] else 0)
                delivered_date = c2.date_input("Delivery date", date.today(), key="order_delivery_date")
                if c3.button("Save status", type="primary"):
                    try:
                        set_order_status(int(order_id), new_status, delivered_date.isoformat())
                        st.success("Order status updated.")
                        st.rerun()
                    except BusinessError as exc:
                        st.error(str(exc))
                with st.expander("Record an order payment or refund"):
                    payment_type = st.selectbox("Payment type", ["Advance","Settlement"])
                    amount = st.number_input("Amount (₹)", min_value=.01, value=max(.01, float(selected_order.advance_required if payment_type == "Advance" else selected_order.balance)), step=100.0, key="order_payment_amount")
                    pay_date = st.date_input("Payment date", date.today(), key="order_payment_date")
                    method = st.selectbox("Payment method", ["Bank transfer","Credit card","Cash","Cheque","Other"], key="order_payment_method")
                    reference = st.text_input("Reference", key="order_payment_reference")
                    if st.button("Record order payment"):
                        try:
                            record_order_payment(int(order_id), amount, pay_date.isoformat(), payment_type, method, reference)
                            st.success("Order payment recorded.")
                            st.rerun()
                        except BusinessError as exc:
                            st.error(str(exc))
                cancel_reason = st.text_input("Cancellation reason (recorded in order history)", key="cancel_reason")
                if st.button("Cancel order using current policy", key="cancel_order"):
                    try:
                        refund = cancel_distributor_order(int(order_id), reason=cancel_reason)
                        st.success(f"Order cancelled. Refund due under the saved policy: {money(refund)}.")
                        st.rerun()
                    except BusinessError as exc:
                        st.error(str(exc))
            else:
                st.info(f"Refund due: {money(selected_order.cancellation_refund_due)}")
                refund_paid = query_df("SELECT COALESCE(SUM(amount),0) n FROM order_payments WHERE order_id=? AND payment_type='Refund'", (int(order_id),)).iloc[0,0]
                refund_due = max(0, float(selected_order.cancellation_refund_due) - float(refund_paid))
                if refund_due > .005:
                    refund_amount = st.number_input("Refund payment (₹)", min_value=.01, max_value=refund_due, value=refund_due, step=100.0, key="refund_amount")
                    if st.button("Record refund"):
                        try:
                            record_order_payment(int(order_id), refund_amount, date.today().isoformat(), "Refund")
                            st.success("Refund recorded.")
                            st.rerun()
                        except BusinessError as exc:
                            st.error(str(exc))
            detail = query_df("SELECT product_name,quantity,unit_price,estimated_material_cost FROM distributor_order_items WHERE order_id=?", (int(order_id),))
            st.dataframe(money_columns(detail, ["unit_price","estimated_material_cost"]), hide_index=True, width="stretch")
            payment_history = query_df("SELECT payment_date,payment_type,amount,method,reference FROM order_payments WHERE order_id=? ORDER BY payment_date DESC", (int(order_id),))
            st.dataframe(money_columns(payment_history, ["amount"]), hide_index=True, width="stretch")
            status_history = query_df("SELECT changed_at,from_status,to_status,note FROM order_status_history WHERE order_id=? ORDER BY id DESC", (int(order_id),))
            st.caption("Order confirmation, production, delivery, and cancellation history")
            st.dataframe(status_history, hide_index=True, width="stretch")
    with tab_production:
        st.subheader("Production commitments and material readiness")
        st.caption("Recommendations are advisory. A Minvit Pharma team member decides whether and when to release production.")
        plan = get_production_plan()
        alerts = get_large_order_alerts()
        if alerts:
            st.warning(f"{len(alerts)} large order(s) need review. Large order threshold: {money(plan['large_order_threshold'])}.")
            alert_frame = pd.DataFrame([{**alert,"reasons":"; ".join(alert["reasons"])} for alert in alerts])
            st.dataframe(money_columns(alert_frame, ["total_value","advance_required","advance_received"]), hide_index=True, width="stretch")
        else:
            st.success(f"No large-order confirmation or advance alerts at the current threshold of {money(plan['large_order_threshold'])}.")
        if plan["orders"]:
            st.markdown("**Confirmed production commitments**")
            st.dataframe(money_columns(pd.DataFrame(plan["orders"]), ["total_value","advance_received"]), hide_index=True, width="stretch")
        else:
            st.info("No confirmed or in-production orders are ready for the production commitment view.")
        if plan["excluded_orders"]:
            st.warning("Some large orders are held out of the recommended commitment total until a person reviews their confirmation and advance.")
            st.dataframe(pd.DataFrame(plan["excluded_orders"]), hide_index=True, width="stretch")
        st.markdown("**Material demand compared with available inventory**")
        stock_plan = pd.DataFrame(plan["materials"])
        st.dataframe(stock_plan, hide_index=True, width="stretch")
        if not stock_plan.empty:
            shortages = stock_plan[stock_plan.shortage > 0]
            if not shortages.empty:
                st.warning("Shortages are estimates from confirmed commitments and current stock counts; verify the physical stock before planning batches.")
            with st.expander("Update a physical inventory count"):
                with st.form("inventory_update"):
                    material_rows = query_df("SELECT id,name,unit FROM raw_materials ORDER BY name")
                    if material_rows.empty:
                        st.info("Add raw materials before entering inventory.")
                    else:
                        inventory_id = st.selectbox("Material", material_rows.id.tolist(), format_func=lambda value: f"{material_rows.loc[material_rows.id==value,'name'].iloc[0]} ({material_rows.loc[material_rows.id==value,'unit'].iloc[0]})")
                        inventory_qty = st.number_input("Physical quantity on hand", min_value=0.0, value=0.0, step=1.0)
                        inventory_date = st.date_input("Count date", date.today())
                        inventory_notes = st.text_input("Inventory count note")
                        inventory_submit = st.form_submit_button("Save inventory count")
                if not material_rows.empty and inventory_submit:
                    try:
                        save_inventory_quantity(int(inventory_id), inventory_qty, inventory_date.isoformat(), inventory_notes)
                        st.success("Inventory count saved.")
                        st.rerun()
                    except BusinessError as exc:
                        st.error(str(exc))
        st.markdown("**Cancellation history**")
        cancellations = query_df("""SELECT d.name AS distributor,o.order_number,h.changed_at,h.note AS cancellation_reason
            FROM order_status_history h JOIN distributor_orders o ON o.id=h.order_id JOIN distributors d ON d.id=o.distributor_id
            WHERE h.to_status='Cancelled' ORDER BY h.changed_at DESC,h.id DESC""")
        if cancellations.empty:
            st.caption("No cancellations have been recorded.")
        else:
            st.dataframe(cancellations, hide_index=True, width="stretch")
    with tab_policy:
        with connect(DB_PATH) as con:
            settings = {
                "advance_material_coverage_percent":100.0,
                "cancellation_refund_percent":100.0,
                "cancellation_fee":0.0,
                "large_order_threshold_inr":250000.0,
            }
            settings.update({row["setting_key"]:float(row["setting_value"]) for row in con.execute("SELECT setting_key,setting_value FROM business_settings")})
        st.markdown("Policy changes apply to new orders or cancellations from this point onward. Existing orders retain their cancellation calculation.")
        with st.form("order_policy"):
            coverage = st.slider("Advance as a percentage of estimated raw material cost", 0.0, 100.0, settings["advance_material_coverage_percent"], 1.0)
            refund_percent = st.slider("Cancellation refund percentage of payments received", 0.0, 100.0, settings["cancellation_refund_percent"], 1.0)
            fee = st.number_input("Cancellation fee (₹)", min_value=0.0, value=settings["cancellation_fee"], step=100.0)
            large_threshold = st.number_input("Large-order review threshold (₹)", min_value=0.0, value=settings["large_order_threshold_inr"], step=25000.0)
            submit = st.form_submit_button("Save order policies", type="primary")
        if submit:
            set_business_setting("advance_material_coverage_percent", coverage)
            set_business_setting("cancellation_refund_percent", refund_percent)
            set_business_setting("cancellation_fee", fee)
            set_business_setting("large_order_threshold_inr", large_threshold)
            st.success("Order policies saved.")

else:
    st.title("Expenses & budgets")
    st.caption("Record operating costs and compare actual spending with monthly or annual plans.")
    tab_expense, tab_budget, tab_report = st.tabs(["Expenses", "Set budgets", "Budget report"])
    with tab_expense:
        with st.form("expense_add", clear_on_submit=True):
            c1,c2 = st.columns(2)
            expense_date = c1.date_input("Expense date", date.today())
            category = c2.selectbox("Category", EXPENSE_CATEGORIES)
            description = st.text_input("Description")
            amount = st.number_input("Amount (₹)", min_value=.01, value=.01, step=100.0)
            submit = st.form_submit_button("Record expense", type="primary")
        if submit:
            try:
                save_expense(expense_date.isoformat(), category, description, amount)
                st.success("Expense recorded.")
                st.rerun()
            except BusinessError as exc:
                st.error(str(exc))
        expenses = query_df("SELECT expense_date,category,description,amount,CASE WHEN is_demo=1 THEN 'Fictional sample data' ELSE 'Business record' END AS record_type FROM expenses ORDER BY expense_date DESC,id DESC")
        if not expenses.empty:
            c1,c2 = st.columns(2)
            category_filter = c1.selectbox("Filter category", ["All"] + EXPENSE_CATEGORIES)
            month_filter = c2.text_input("Filter month (YYYY-MM)")
            shown = expenses
            if category_filter != "All":
                shown = shown[shown.category == category_filter]
            if month_filter:
                shown = shown[shown.expense_date.str.startswith(month_filter)]
            st.dataframe(money_columns(shown, ["amount"]), hide_index=True, width="stretch")
    with tab_budget:
        with st.form("budget_add"):
            period_type = st.selectbox("Budget period", ["Monthly","Yearly"])
            period_date = st.date_input("Budget month or year", date.today())
            category = st.selectbox("Category", EXPENSE_CATEGORIES, key="budget_category")
            amount = st.number_input("Planned amount (₹)", min_value=0.0, value=0.0, step=1000.0)
            notes = st.text_input("Notes", key="budget_notes")
            submit = st.form_submit_button("Save budget", type="primary")
        if submit:
            try:
                period_key = period_date.strftime("%Y-%m" if period_type == "Monthly" else "%Y")
                save_budget(period_type, period_key, category, amount, notes)
                st.success(f"{period_type} budget saved for {period_key} · {category}.")
            except BusinessError as exc:
                st.error(str(exc))
        budgets = query_df("SELECT period_type,period_key,category,amount,notes FROM budgets ORDER BY period_type,period_key DESC,category")
        st.dataframe(money_columns(budgets, ["amount"]), hide_index=True, width="stretch")
    with tab_report:
        report_type = st.selectbox("Report period", ["Monthly","Yearly"], key="report_type")
        report_date = st.date_input("Select month or year", date.today(), key="report_date")
        period_key = report_date.strftime("%Y-%m" if report_type == "Monthly" else "%Y")
        budgets = query_df("SELECT category,amount planned FROM budgets WHERE period_type=? AND period_key=?", (report_type,period_key))
        if report_type == "Monthly":
            actuals = query_df("SELECT category,SUM(amount) actual FROM expenses WHERE substr(expense_date,1,7)=? GROUP BY category", (period_key,))
        else:
            actuals = query_df("SELECT category,SUM(amount) actual FROM expenses WHERE substr(expense_date,1,4)=? GROUP BY category", (period_key,))
        report = budgets.merge(actuals, on="category", how="outer").fillna(0)
        if report.empty:
            st.info("There are no budgets or expenses for this period yet.")
        else:
            report["planned"] = pd.to_numeric(report["planned"], errors="coerce").fillna(0.0)
            report["actual"] = pd.to_numeric(report["actual"], errors="coerce").fillna(0.0)
            report["utilisation_percent"] = report.apply(lambda row: 100 * row.actual / row.planned if row.planned else 0, axis=1)
            report["variance"] = report.planned - report.actual
            st.dataframe(money_columns(report, ["planned","actual","variance"]), hide_index=True, width="stretch")
            budget_chart = px.bar(report, x="category", y=["planned","actual"], barmode="group", labels={"value":"Amount (₹)","category":"Category","variable":"Series"}, color_discrete_map={"planned":"#8eaaa2","actual":"#17816e"})
            budget_chart = format_inr_axis(budget_chart, list(report["planned"]) + list(report["actual"]))
            st.plotly_chart(budget_chart, width="stretch")
            overspent = report[report.actual > report.planned]
            if not overspent.empty:
                st.warning("Over budget: " + ", ".join(f"{row.category} by {money(row.actual-row.planned)}" for _, row in overspent.iterrows()))
