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
                      save_inventory_quantity, get_production_plan, get_large_order_alerts, format_inr,
                      set_supplier_quote_approval, supplier_quotes_for_invoice,
                      verify_invoice_against_quote, resolve_invoice_verification,
                      verify_order_advance, order_material_breakdown,
                      save_order_material_tracking, save_inventory_batch, inventory_alerts,
                      get_order_payment_issues)
from database import DB_PATH, clear_business_data, connect, initialize_database, query_df
from demo_seed import ensure_sample_data

FAVICON_PATH = Path(__file__).resolve().parent / "assets" / "minvit_pharma_favicon.svg"

st.set_page_config(
    page_title="Minvit Pharma",
    page_icon=str(FAVICON_PATH),
    layout="wide",
)
initialize_database()
ensure_sample_data()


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


def navigate_to(page_name: str):
    st.session_state["navigation_page"] = page_name


st.markdown("""
<style>
.stApp {background:#f7f8fa;color:#1d302d}
[data-testid="stHeader"] {background:rgba(247,248,250,.94)}
div.block-container {padding:2rem 2.2rem 3rem;max-width:1500px}
[data-testid="stSidebar"] {background:#fff;border-right:1px solid #e6e9ed}
[data-testid="stSidebar"] > div:first-child {padding-top:1.4rem}
[data-testid="stSidebar"] * {color:#253936}
[data-testid="stSidebar"] [data-testid="stCaptionContainer"] p {color:#6c7b78}
[data-testid="stSidebar"] [data-testid="stButton"] {margin:.15rem 0}
[data-testid="stSidebar"] [data-testid="stButton"] > button {justify-content:flex-start;text-align:left;padding:.62rem .8rem;min-height:2.7rem;font-size:.93rem}
[data-testid="stSidebar"] [data-testid="stButton"] > button[kind="primary"] {background:#e7f2ef;border-color:#e7f2ef;color:#126b5e;box-shadow:inset 3px 0 #168c7c;font-weight:650}
[data-testid="stSidebar"] [data-testid="stButton"] > button[kind="tertiary"] {background:transparent;border-color:transparent;color:#52645f}
[data-testid="stSidebar"] [data-testid="stButton"] > button[kind="tertiary"]:hover {background:#f1f6f4;border-color:#f1f6f4;color:#126b5e}
[data-testid="stSidebar"] [data-testid="stButton"] [data-testid="stMarkdownContainer"] p {margin:0}
[data-testid="stMetric"] {background:#fff;padding:1.1rem 1.15rem;border:1px solid #e5e9ec;border-radius:12px;box-shadow:0 2px 8px rgba(26,45,40,.035)}
[data-testid="stMetricLabel"] {color:#687773;font-size:.86rem}
[data-testid="stMetricValue"] {color:#173d36;font-size:1.55rem;font-weight:650}
[data-testid="stVerticalBlockBorderWrapper"] {border-color:#e5e9ec!important;border-radius:12px}
[data-testid="stDataFrame"] {border:1px solid #e5e9ec;border-radius:10px;overflow:hidden}
[data-testid="stDataFrame"] [role="columnheader"] {font-weight:650}
[data-testid="stTabs"] [role="tablist"] {gap:.35rem;border-bottom:1px solid #e5e9ec}
[data-testid="stTabs"] [role="tab"] {padding:.65rem .9rem;color:#62716d}
[data-testid="stTabs"] [role="tab"][aria-selected="true"] {color:#126b5e;border-bottom-color:#168c7c}
[data-testid="stForm"] {background:#fff;border:1px solid #e5e9ec;border-radius:12px;padding:.8rem .95rem}
[data-testid="stWidgetLabel"] p {font-size:.88rem;color:#40554f}
[data-testid="stVerticalBlock"] > [data-testid="stElementContainer"] {margin-bottom:.12rem}
[data-testid="stExpander"] {background:#fff;border:1px solid #e5e9ec;border-radius:10px}
div[data-testid="stButton"] > button {border-radius:9px;min-height:2.55rem;border-color:#d9e2df;color:#21423b;font-weight:550}
div[data-testid="stButton"] > button:hover {border-color:#168c7c;color:#126b5e;background:#f2f8f6}
div[data-testid="stButton"] > button[kind="primary"] {background:#137968;border-color:#137968;color:#fff}
div[data-testid="stButton"] > button[kind="primary"]:hover {background:#0e6658;border-color:#0e6658;color:#fff}
[data-testid="stTextInput"] input,[data-testid="stNumberInput"] input,[data-testid="stDateInput"] input,[data-testid="stTextArea"] textarea,[data-testid="stSelectbox"] div[data-baseweb="select"] > div {border-radius:8px}
h1 {color:#183b34;letter-spacing:-.025em;font-size:2rem!important}
h2 {color:#23453e;font-size:1.3rem!important}
h3 {color:#2b4a43;font-size:1.08rem!important}
.sidebar-section-label {margin:.65rem .8rem .35rem;color:#87938f;font-size:.7rem;font-weight:700;letter-spacing:.09em}
.kpi-card {height:100%;min-height:120px;display:flex;align-items:center;gap:14px;padding:19px 18px;background:#fff;border:1px solid #e5e9ec;border-radius:13px;box-shadow:0 3px 11px rgba(26,45,40,.045)}
.kpi-icon {width:42px;height:42px;flex:0 0 42px;display:grid;place-items:center;border-radius:12px;background:var(--icon-bg,#e8f3f0);color:var(--icon-color,#147765)}
.kpi-icon svg {width:21px;height:21px;stroke:currentColor;fill:none;stroke-width:1.8;stroke-linecap:round;stroke-linejoin:round}
.kpi-label {color:#6a7975;font-size:.82rem;font-weight:550;line-height:1.35;margin-bottom:6px}
.kpi-value {color:#173d36;font-size:1.38rem;font-weight:700;line-height:1.2;letter-spacing:-.02em;overflow-wrap:anywhere}
@media (max-width: 800px) {div.block-container {padding:1.2rem 1rem 2rem} h1 {font-size:1.7rem!important}}
@media (max-width: 600px) {.kpi-card {min-height:94px;padding:14px 12px;gap:10px}.kpi-icon {width:36px;height:36px;flex-basis:36px}.kpi-value {font-size:1.08rem}}
</style>
""", unsafe_allow_html=True)

brand_icon, brand_name = st.sidebar.columns([1, 5], vertical_alignment="center", gap="small")
brand_icon.image(str(FAVICON_PATH), width=36)
brand_name.markdown("<div style='font-size:1.35rem;font-weight:700;line-height:1.1'>Minvit Pharma</div>", unsafe_allow_html=True)
st.sidebar.caption("Supplement Manufacturing & Business Operations")
page_options = ["Overview", "Suppliers", "Invoices & payments", "Procurement", "Distributors & orders", "Expenses & budgets"]
page_icons = {
    "Overview": ":material/dashboard:",
    "Suppliers": ":material/groups:",
    "Invoices & payments": ":material/receipt_long:",
    "Procurement": ":material/inventory_2:",
    "Distributors & orders": ":material/local_shipping:",
    "Expenses & budgets": ":material/account_balance_wallet:",
}
if "navigation_page" not in st.session_state:
    st.session_state["navigation_page"] = "Overview"
st.sidebar.markdown("<div class='sidebar-section-label'>WORKSPACE</div>", unsafe_allow_html=True)
for page_option in page_options:
    st.sidebar.button(
        page_option,
        key=f"nav_{page_option.lower().replace(' ', '_').replace('&', 'and')}",
        icon=page_icons[page_option],
        type="primary" if st.session_state.navigation_page == page_option else "tertiary",
        use_container_width=True,
        on_click=navigate_to,
        args=(page_option,),
    )
page = st.session_state.navigation_page
with st.sidebar.expander("About Minvit Pharma"):
    st.caption("Manufacturing and distributing zinc, iron and multivitamin tablets, protein powders, children's vitamin syrups and liquid nutritional supplements for animals.")
st.sidebar.divider()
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


TABLE_COLUMN_LABELS = {
    "contact_person": "Contact person",
    "invoice_number": "Invoice number",
    "invoice_date": "Invoice date",
    "due_date": "Due date",
    "unit_price": "Unit price",
    "total_amount": "Invoice total",
    "total_value": "Order value",
    "estimated_material_cost": "Est. material cost",
    "advance_required": "Required raw-material advance",
    "required_advance": "Required raw-material advance",
    "net_received": "Amount received",
    "remaining_advance": "Remaining amount",
    "credit status": "Credit status",
    "payment_date": "Payment date",
    "record_type": "Record type",
    "quote_quantity": "Quote quantity",
    "discount_percent": "Discount (%)",
    "quality_rating": "Quality rating",
    "delivery_days": "Delivery days",
    "transport_cost": "Transport cost",
    "landed_unit_cost": "Landed unit cost",
    "required_for_confirmed_orders": "Required for confirmed orders",
    "available_inventory": "Available inventory",
    "reorder_level": "Reorder level",
    "stock_status": "Stock status",
    "utilisation_percent": "Budget used (%)",
    "overall_score": "Overall score",
    "recommendation": "Recommendation",
    "approval_status": "Quote approval",
    "minimum_order_quantity": "Minimum order quantity (MOQ)",
    "payment_terms": "Payment terms",
    "total_purchasing_cost": "Total purchasing cost",
    "advance_verified": "Advance verified",
    "confirmation_status": "Confirmation status",
    "amount_received": "Amount received",
    "payment_status": "Payment status",
    "payment_verification_status": "Payment verification",
    "remaining_amount": "Remaining amount",
    "estimated_unit_cost": "Estimated unit cost",
    "estimated_cost": "Estimated material cost",
    "required_quantity": "Required quantity",
    "available_stock": "Available stock",
    "shortage": "Shortage",
    "purchased_quantity": "Purchased quantity",
    "allocated_quantity": "Allocated quantity",
    "purchased_cost": "Purchased material cost",
    "batch_number": "Batch number",
    "expiry_date": "Expiry date",
    "cancellation_material_cost": "Purchased material cost",
    "cancellation_adjustment_amount": "Proposed adjustment",
    "quantity_difference": "Quantity difference",
    "unit_price_difference": "Unit price difference",
    "invoice_total": "Invoice total",
    "reference_total": "Reference total",
    "potential_extra_amount": "Potential extra payable",
    "compared_at": "Compared at",
    "resolution_note": "Resolution note",
}


def table_status_style(value):
    label = str(value).strip().lower()
    if "partial" in label or "pending" in label or "production" in label or "below reorder" in label or "not delivered" in label:
        return "background-color:#fff4df;color:#8a5a00;font-weight:650;border-radius:8px"
    if "overdue" in label or "cancelled" in label or "short" in label or "overspent" in label:
        return "background-color:#fdeceb;color:#a6342b;font-weight:650;border-radius:8px"
    if label in {"paid", "delivered", "confirmed", "covered", "on time", "recommended", "approved", "resolved", "no discrepancy"}:
        return "background-color:#e8f5ee;color:#176c48;font-weight:650;border-radius:8px"
    if label in {"not approved", "unapproved", "needs review"}:
        return "background-color:#fff4df;color:#8a5a00;font-weight:650;border-radius:8px"
    if label == "alternative" or "sample data" in label or "no history" in label:
        return "background-color:#edf2fb;color:#435e91;font-weight:600;border-radius:8px"
    return ""


def show_table(frame, hide_index=True, width="stretch"):
    """Render a readable, lightly striped table without changing its data."""
    display = frame.copy()
    display.columns = [
        TABLE_COLUMN_LABELS.get(str(column).lower(), str(column).replace("_", " ").title())
        for column in display.columns
    ]
    styled = display.style.set_table_styles([
        {"selector": "th", "props": [("background-color", "#f1f5f4"), ("color", "#344b45"), ("font-weight", "650"), ("border-bottom", "1px solid #dfe7e4"), ("padding", ".6rem .7rem")]},
        {"selector": "td", "props": [("color", "#263d37"), ("border-bottom", "1px solid #edf0ef"), ("padding", ".52rem .7rem")]},
        {"selector": "tbody tr:nth-child(even)", "props": [("background-color", "#f8faf9")]},
    ])
    status_columns = [column for column, original in zip(display.columns, frame.columns) if "status" in str(original).lower() or "record_type" in str(original).lower() or "recommend" in str(original).lower()]
    if status_columns:
        styled = styled.map(table_status_style, subset=status_columns)
    st.dataframe(styled, hide_index=hide_index, width=width)


def dashboard_card(container, label, value, icon_svg, accent="#137968", tint="#e8f3f0"):
    container.markdown(
        f"""<div class="kpi-card" style="--icon-color:{accent};--icon-bg:{tint}">
            <div class="kpi-icon">{icon_svg}</div>
            <div><div class="kpi-label">{label}</div><div class="kpi-value">{value}</div></div>
        </div>""",
        unsafe_allow_html=True,
    )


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
               i.total_amount-COALESCE(SUM(p.amount),0) AS outstanding,
               v.status AS verification_status, v.potential_extra_amount
        FROM invoices i JOIN suppliers s ON s.id=i.supplier_id
        LEFT JOIN supplier_payments p ON p.invoice_id=i.id
        LEFT JOIN invoice_verifications v ON v.id=(SELECT MAX(v2.id) FROM invoice_verifications v2 WHERE v2.invoice_id=i.id)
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
    st.title("Business overview")
    reset_feedback = st.session_state.pop("demo_reset_feedback", None)
    if reset_feedback:
        level, message = reset_feedback
        if level == "success":
            st.success(message)
        else:
            st.error(message)
    st.caption("A clear view of Minvit Pharma operations, payments, and spending.")
    st.markdown("#### Quick actions")
    actions = st.columns(4)
    actions[0].button("＋ Add supplier", on_click=navigate_to, args=("Suppliers",), use_container_width=True)
    actions[1].button("＋ Add invoice", on_click=navigate_to, args=("Invoices & payments",), use_container_width=True)
    actions[2].button("＋ Create order", on_click=navigate_to, args=("Distributors & orders",), use_container_width=True)
    actions[3].button("＋ Record expense", on_click=navigate_to, args=("Expenses & budgets",), use_container_width=True)
    all_invoices = invoice_frame()
    supplier_count = int(query_df("SELECT COUNT(*) n FROM suppliers").iloc[0, 0])
    total = float(all_invoices.total_amount.sum()) if not all_invoices.empty else 0
    paid = float(all_invoices.paid.sum()) if not all_invoices.empty else 0
    overdue = float(all_invoices.loc[all_invoices.status == "Overdue", "outstanding"].sum()) if not all_invoices.empty else 0
    month_key = date.today().strftime("%Y-%m")
    year_key = date.today().strftime("%Y")
    monthly_expenses = float(query_df("SELECT COALESCE(SUM(amount),0) FROM expenses WHERE substr(expense_date,1,7)=?", (month_key,)).iloc[0,0])
    yearly_expenses = float(query_df("SELECT COALESCE(SUM(amount),0) FROM expenses WHERE substr(expense_date,1,4)=?", (year_key,)).iloc[0,0])
    month_budget = float(query_df("SELECT COALESCE(SUM(amount),0) FROM budgets WHERE period_type='Monthly' AND period_key=?", (month_key,)).iloc[0,0])
    distributor_orders_total = float(query_df("SELECT COALESCE(SUM(total_value),0) FROM distributor_orders WHERE status!='Cancelled'").iloc[0,0])
    distributor_outstanding = float(query_df("""SELECT COALESCE(SUM(o.total_value-COALESCE(p.net_paid,0)),0) FROM distributor_orders o
        LEFT JOIN (SELECT order_id,SUM(CASE WHEN payment_type='Refund' THEN -amount ELSE amount END) net_paid FROM order_payments GROUP BY order_id) p ON p.order_id=o.id
        WHERE o.status!='Cancelled'""").iloc[0,0])
    st.markdown("#### Key figures")
    cols = st.columns(4)
    dashboard_card(cols[0], "Supplier procurement", money(total), '<svg viewBox="0 0 24 24"><path d="M6 3h9l4 4v14H6z"/><path d="M14 3v5h5M9 12h7M9 16h7"/></svg>')
    dashboard_card(cols[1], "Supplier balance due", money(total - paid), '<svg viewBox="0 0 24 24"><rect x="3" y="5" width="18" height="14" rx="2"/><path d="M3 10h18M7 15h3"/></svg>', accent="#75613a", tint="#f6f0e4")
    dashboard_card(cols[2], "Distributor order value", money(distributor_orders_total), '<svg viewBox="0 0 24 24"><path d="M3 7h12v11H3zM15 11h4l3 3v4h-7z"/><circle cx="7.5" cy="19" r="1.5"/><circle cx="18.5" cy="19" r="1.5"/></svg>', accent="#426c8a", tint="#edf3f8")
    dashboard_card(cols[3], "Expenses this month", money(monthly_expenses), '<svg viewBox="0 0 24 24"><path d="M4 19V5M4 19h17M8 15l4-4 3 2 5-6"/><path d="M16 7h4v4"/></svg>', accent="#8a5a62", tint="#f7eef0")
    counts = all_invoices.status.value_counts().to_dict() if not all_invoices.empty else {}
    st.caption(f"Supplier invoices: {len(all_invoices):,} · Paid {counts.get('Paid', 0)} · Partially paid {counts.get('Partially paid', 0)} · Pending {counts.get('Pending', 0)} · Overdue {counts.get('Overdue', 0)}")
    with st.expander("More business indicators"):
        cols = st.columns(4)
        cols[0].metric("Overdue supplier payments", money(overdue))
        cols[1].metric("Distributor outstanding", money(distributor_outstanding))
        cols[2].metric("Expenses this year", money(yearly_expenses))
        cols[3].metric("Active suppliers", supplier_count)
    st.markdown("#### Monthly budget")
    if month_budget > 0:
        st.progress(min(monthly_expenses / month_budget, 1.0), text=f"{monthly_expenses / month_budget:.0%} used · {money(monthly_expenses)} of {money(month_budget)}")
        if monthly_expenses > month_budget:
            st.warning(f"Monthly budget overspent by {money(monthly_expenses - month_budget)}.")
    else:
        st.progress(0.0, text="0% used · No monthly budget set")
    st.subheader("Recent transactions")
    recent = query_df("""SELECT invoice_date AS date,'Supplier invoice' AS type,s.name||' · '||i.invoice_number AS description,i.total_amount AS amount FROM invoices i JOIN suppliers s ON s.id=i.supplier_id
        UNION ALL SELECT expense_date,'Expense',CASE WHEN is_demo=1 THEN '[Sample data] ' ELSE '' END||category||' · '||description,amount FROM expenses
        UNION ALL SELECT payment_date,'Distributor payment',o.order_number||' · '||payment_type,CASE WHEN payment_type='Refund' THEN -amount ELSE amount END FROM order_payments p JOIN distributor_orders o ON o.id=p.order_id
        ORDER BY date DESC LIMIT 12""")
    show_table(money_columns(recent, ["amount"]), hide_index=True, width="stretch")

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
        show_table(directory, hide_index=True, width="stretch")
        if not shown.empty:
            selected = st.selectbox("Supplier purchase history", shown.id.tolist(), format_func=lambda sid: shown.loc[shown.id == sid, "name"].iloc[0])
            history = query_df("SELECT invoice_number,invoice_date,material,quantity,total_amount FROM invoices WHERE supplier_id=? ORDER BY invoice_date DESC", (int(selected),))
            show_table(money_columns(history, ["total_amount"]), hide_index=True, width="stretch")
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
    tab_list, tab_new, tab_payment, tab_history, tab_verify = st.tabs(["Invoice register", "Add invoice", "Record payment", "Payment history", "Invoice verification"])
    with tab_list:
        c1, c2 = st.columns([2,1])
        search = c1.text_input("Search invoices", placeholder="Supplier, invoice number, material…")
        status = c2.selectbox("Status", ["All","Pending","Partially paid","Paid","Overdue"])
        invoices = invoice_frame(search, status)
        invoice_columns = ["supplier","invoice_number","invoice_date","due_date","material","quantity","unit_price","total_amount","paid","outstanding","status","verification_status","potential_extra_amount","record_type"]
        invoice_register = invoices[invoice_columns].copy() if not invoices.empty else invoices
        if not invoice_register.empty:
            invoice_register["potential_extra_amount"] = invoice_register["potential_extra_amount"].map(
                lambda value: money(value) if pd.notna(value) else "—"
            )
        show_table(money_columns(invoice_register, ["unit_price","total_amount","paid","outstanding"]), hide_index=True, width="stretch")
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
        show_table(money_columns(history, ["amount"]), hide_index=True, width="stretch")
    with tab_verify:
        st.caption("Compare invoice quantities and unit prices with an approved quotation from the same supplier. A comparison is saved as a reviewable snapshot.")
        all_invoice_choices = invoice_frame()
        if all_invoice_choices.empty:
            st.info("Add a supplier invoice before starting a verification.")
        else:
            invoice_id = st.selectbox(
                "Invoice to verify", all_invoice_choices.id.tolist(), key="verification_invoice_id",
                format_func=lambda value: f"{all_invoice_choices.loc[all_invoice_choices.id==value,'supplier'].iloc[0]} · {all_invoice_choices.loc[all_invoice_choices.id==value,'invoice_number'].iloc[0]} · {all_invoice_choices.loc[all_invoice_choices.id==value,'material'].iloc[0]}",
            )
            candidates = supplier_quotes_for_invoice(int(invoice_id))
            if not candidates:
                st.info("No matching supplier quotation exists for this supplier and material. Add a quote under Procurement first.")
            else:
                quote_ids = [quote["id"] for quote in candidates]
                quote_id = st.selectbox(
                    "Supplier quotation", quote_ids, key="verification_quote_id",
                    format_func=lambda value: next(
                        f"{quote['quote_material']} · {quote['quoted_on']} · {money(quote['unit_price'])} / {quote['unit']} · {'Approved' if quote['is_approved'] else 'Not approved'}"
                        for quote in candidates if quote["id"] == value
                    ),
                )
                selected_quote = next(quote for quote in candidates if quote["id"] == quote_id)
                if not selected_quote["is_approved"]:
                    approve = st.checkbox("I reviewed this supplier quotation and approve it for invoice verification.", key=f"approve_quote_{quote_id}")
                    if st.button("Approve quotation", type="primary", disabled=not approve, key="approve_invoice_quote"):
                        try:
                            set_supplier_quote_approval(int(quote_id))
                            st.success("Quotation approved for invoice verification.")
                            st.rerun()
                        except BusinessError as exc:
                            st.error(str(exc))
                else:
                    if st.button("Compare invoice with approved quotation", type="primary", key="compare_invoice_quote"):
                        try:
                            verify_invoice_against_quote(int(invoice_id), int(quote_id))
                            st.success("Invoice comparison saved for review.")
                            st.rerun()
                        except BusinessError as exc:
                            st.error(str(exc))

            verification_history = query_df("""SELECT v.id,v.compared_at,m.name AS quote_material,v.invoice_quantity,v.reference_quantity,
                v.quantity_difference,v.invoice_unit_price,v.reference_unit_price,v.unit_price_difference,
                v.invoice_total,v.reference_total,v.potential_extra_amount,v.status,v.resolution_note
                FROM invoice_verifications v JOIN supplier_quotes q ON q.id=v.supplier_quote_id
                JOIN raw_materials m ON m.id=q.material_id
                WHERE v.invoice_id=? ORDER BY v.id DESC""", (int(invoice_id),))
            if not verification_history.empty:
                latest = verification_history.iloc[0]
                st.markdown("#### Latest comparison")
                if latest.status == "Needs review":
                    st.warning("Quantity or price differs from the approved quotation. Review the amounts before resolving.")
                elif latest.status == "Resolved":
                    st.success("Discrepancy marked resolved.")
                else:
                    st.success("Invoice matches the approved quotation.")
                c1, c2, c3 = st.columns(3)
                c1.metric("Quantity difference", f"{latest.quantity_difference:+g}")
                c2.metric("Unit price difference", money(latest.unit_price_difference))
                c3.metric("Potential extra payable", money(latest.potential_extra_amount))
                st.caption(f"Invoice {latest.invoice_quantity:g} × {money(latest.invoice_unit_price)} = {money(latest.invoice_total)} · Reference {latest.reference_quantity:g} × {money(latest.reference_unit_price)} = {money(latest.reference_total)}")
                if latest.status == "Needs review":
                    resolution_note = st.text_input("Resolution note (optional)", key=f"resolution_note_{int(latest.id)}")
                    if st.button("Mark discrepancy resolved", type="primary", key=f"resolve_verification_{int(latest.id)}"):
                        try:
                            resolve_invoice_verification(int(latest.id), resolution_note)
                            st.success("Discrepancy marked resolved.")
                            st.rerun()
                        except BusinessError as exc:
                            st.error(str(exc))
                st.markdown("#### Verification history")
                show_table(money_columns(verification_history, ["invoice_unit_price","reference_unit_price","invoice_total","reference_total","potential_extra_amount"]), hide_index=True, width="stretch")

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
            show_table(materials[["name","unit","reorder_level","notes","record_type"]] if not materials.empty else materials, hide_index=True, width="stretch")
            stock_alerts = inventory_alerts()
            if stock_alerts["low_stock"]:
                st.warning(f"{len(stock_alerts['low_stock'])} material(s) are below their reorder level.")
                show_table(pd.DataFrame(stock_alerts["low_stock"]), hide_index=True, width="stretch")
            if stock_alerts["expired"]:
                st.error(f"{len(stock_alerts['expired'])} batch(es) are past expiry; check stock before allocation.")
                show_table(pd.DataFrame(stock_alerts["expired"]), hide_index=True, width="stretch")
            if stock_alerts["near_expiry"]:
                st.warning(f"{len(stock_alerts['near_expiry'])} batch(es) expire within 60 days.")
                show_table(pd.DataFrame(stock_alerts["near_expiry"]), hide_index=True, width="stretch")
            if not materials.empty:
                st.markdown("#### Receive a material batch")
                with st.form("inventory_batch_add"):
                    batch_material = st.selectbox("Material", materials.id.tolist(), format_func=lambda value: materials.loc[materials.id == value, "name"].iloc[0])
                    b1,b2,b3 = st.columns(3)
                    batch_number = b1.text_input("Batch number *")
                    batch_quantity = b2.number_input("Quantity received", min_value=.001, value=1.0, step=1.0)
                    batch_received = b3.date_input("Received date", date.today())
                    batch_has_expiry = st.checkbox("Batch has an expiry date", value=True)
                    batch_expiry = st.date_input("Expiry date", date.today() + timedelta(days=365)) if batch_has_expiry else None
                    batch_notes = st.text_input("Batch notes")
                    batch_submit = st.form_submit_button("Save batch and add to available stock")
                if batch_submit:
                    try:
                        save_inventory_batch(int(batch_material), batch_number, batch_quantity, batch_received.isoformat(), batch_expiry.isoformat() if batch_expiry else None, batch_notes)
                        st.success("Batch saved and stock updated.")
                        st.rerun()
                    except BusinessError as exc:
                        st.error(str(exc))
                batches = query_df("SELECT m.name material,m.unit,b.batch_number,b.quantity,b.received_date,b.expiry_date,b.notes FROM inventory_batches b JOIN raw_materials m ON m.id=b.material_id ORDER BY b.expiry_date,b.batch_number")
                if not batches.empty:
                    st.markdown("#### Inventory batches")
                    show_table(batches, hide_index=True, width="stretch")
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
                c7, c8 = st.columns(2)
                moq = c7.number_input("Minimum order quantity (MOQ)", min_value=0.0, value=1.0, step=1.0, help="Set the supplier's minimum purchasable quantity.")
                payment_terms = c8.text_input("Payment terms", placeholder="e.g. 30% advance, balance before dispatch")
                notes = st.text_input("Quote notes")
                submit = st.form_submit_button("Save quote", type="primary")
            if submit:
                try:
                    save_supplier_quote(dict(supplier_id=supplier_id, material_id=material_id, quoted_on=quoted_on.isoformat(), unit_price=price, quote_quantity=quote_quantity, minimum_order_quantity=moq, payment_terms=payment_terms, discount_percent=discount, quality_rating=quality, delivery_days=delivery, transport_cost=transport, notes=notes))
                    st.success("Supplier quote saved.")
                    st.rerun()
                except BusinessError as exc:
                    st.error(str(exc))
    with tab_compare:
        if materials.empty:
            st.info("Add raw materials and supplier quotes to compare purchasing options.")
        else:
            st.caption("Total purchasing cost applies the discount at the stated MOQ; when MOQ is unspecified it uses the quoted quantity. Transport is added once. The recommended supplier has the highest score: landed cost 40%, quality 30%, delivery time 20%, and transport cost 10%. The recommendation remains advisory.")
            comparison_rows = []
            for _, material_row in materials.iterrows():
                material_offers = recommend_suppliers(int(material_row.id))
                for rank, offer in enumerate(material_offers):
                    comparison_rows.append({
                        "material": material_row["name"], "supplier": offer["supplier"], "unit": offer["unit"],
                        "unit_price": offer["unit_price"], "discount_percent": offer["discount_percent"],
                        "minimum_order_quantity": offer["minimum_order_quantity"], "payment_terms": offer.get("payment_terms", "") or "Not specified",
                        "total_purchasing_cost": offer["total_purchasing_cost"],
                        "landed_unit_cost": offer["landed_unit_cost"], "quality_rating": offer["quality_rating"],
                        "delivery_days": offer["delivery_days"], "transport_cost": offer["transport_cost"],
                        "overall_score": offer["score"], "recommendation": "Recommended" if rank == 0 else "Alternative",
                        "approval_status": "Approved" if offer["is_approved"] else "Not approved",
                    })
            if comparison_rows:
                comparison = pd.DataFrame(comparison_rows)
                st.markdown("#### All materials")
                compare_columns = ["material","supplier","minimum_order_quantity","payment_terms","unit_price","discount_percent","transport_cost","total_purchasing_cost","landed_unit_cost","quality_rating","delivery_days","overall_score","recommendation","approval_status"]
                comparison = comparison[compare_columns]
                comparison = money_columns(comparison, ["unit_price","total_purchasing_cost","landed_unit_cost","transport_cost"])
                comparison["discount_percent"] = comparison.discount_percent.map(lambda value: f"{value:g}%")
                comparison["minimum_order_quantity"] = comparison.minimum_order_quantity.map(lambda value: f"{value:g}" if value else "Not specified")
                comparison["quality_rating"] = comparison.quality_rating.map(lambda value: f"{value:g} / 5")
                comparison["delivery_days"] = comparison.delivery_days.map(lambda value: f"{value} days")
                comparison["overall_score"] = comparison.overall_score.map(lambda value: f"{value:g} / 100")
                show_table(comparison, hide_index=True, width="stretch")
            else:
                st.info("No supplier quotes have been recorded yet.")
            st.caption("Scores are decision support only. Review supplier details before choosing a vendor.")
            with st.expander("Inspect one material's quote details"):
                material_id = st.selectbox("Material", materials.id.tolist(), format_func=lambda value: materials.loc[materials.id == value, "name"].iloc[0], key="compare_material")
                offers = recommend_suppliers(int(material_id))
                if offers:
                    best = offers[0]
                    st.success(f"Highest balanced score: {best['supplier']} · {best['score']}/100")
                    st.caption(best["score_explanation"])
                    quote_df = pd.DataFrame(offers)
                    quote_df["approval_status"] = quote_df.is_approved.map({1:"Approved",0:"Not approved"})
                    quote_df["minimum_order_quantity"] = quote_df.minimum_order_quantity.map(lambda value: f"{value:g}" if value else "Not specified")
                    quote_columns = ["supplier","quoted_on","minimum_order_quantity","payment_terms","unit_price","discount_percent","total_purchasing_cost","landed_unit_cost","quality_rating","delivery_days","transport_cost","score","approval_status"]
                    show_table(money_columns(quote_df[quote_columns], ["unit_price","total_purchasing_cost","landed_unit_cost","transport_cost"]), hide_index=True, width="stretch")
                else:
                    st.info("No quotes are available for this material yet.")
                if offers:
                    cheapest = min(offers, key=lambda item: item["landed_unit_cost"])
                    st.info(f"Lowest estimated landed unit cost is {cheapest['supplier']} at {money(cheapest['landed_unit_cost'])}; the recommendation can differ because quality, delivery, and transport also count.")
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
            show_table(reqs, hide_index=True, width="stretch")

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
                show_table(pd.DataFrame(distributor_rows), hide_index=True, width="stretch")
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
                show_table(money_columns(history, ["total_value"]), hide_index=True, width="stretch")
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
                        st.success(f"Order created · Value {money(total)} · Full raw-material amount required before confirmation: {money(advance)}.")
                    except BusinessError as exc:
                        st.error(str(exc))
        orders = query_df("""SELECT o.id,o.order_number,d.name distributor,o.order_date,o.status,o.advance_verified,o.delivered_date,o.credit_due_date,o.total_value,o.estimated_material_cost,o.estimated_material_cost AS required_advance,
            o.cancellation_refund_due,o.cancellation_material_cost,o.cancellation_adjustment_amount,
            COALESCE(SUM(CASE WHEN p.payment_type='Refund' THEN -p.amount ELSE p.amount END),0) AS net_received
            FROM distributor_orders o JOIN distributors d ON d.id=o.distributor_id LEFT JOIN order_payments p ON p.order_id=o.id GROUP BY o.id ORDER BY o.order_date DESC""")
        payment_issues = get_order_payment_issues()
        if payment_issues:
            st.warning(f"{len(payment_issues)} existing confirmed/production order(s) need manual payment review. No order status or payment history was changed.")
            issue_frame = pd.DataFrame(payment_issues)
            show_table(money_columns(issue_frame[["order_number","distributor","status","required_advance","amount_received","remaining_amount","payment_status"]], ["required_advance","amount_received","remaining_amount"]), hide_index=True, width="stretch")
        if not orders.empty:
            orders["balance"] = (orders.total_value - orders.net_received).clip(lower=0)
            orders["remaining_advance"] = (orders.required_advance - orders.net_received).clip(lower=0)
            issue_map = {int(item["id"]):item for item in payment_issues}
            def payment_label(row):
                if int(row.id) in issue_map:
                    return "Manual review required"
                if row.status == "Pending":
                    return "Verified; pending confirmation" if row.advance_verified else ("Full amount received; verify" if row.net_received + .005 >= row.required_advance else "Advance incomplete")
                if row.status == "Cancelled":
                    return "Not applicable · cancelled"
                if row.status == "Delivered" and not row.advance_verified:
                    return "Historical · not workflow verified"
                return "Verified"
            orders["payment_verification_status"] = orders.apply(payment_label, axis=1)
            orders["confirmation_status"] = orders.apply(lambda row: "Payment review required" if int(row.id) in issue_map else ("Confirmed Production" if row.status in {"Confirmed","In Production","Delivered"} and row.advance_verified else ("Pending confirmation" if row.status in {"Pending","Confirmed"} else row.status)), axis=1)
            orders["credit status"] = orders.apply(lambda r: "Cancelled" if r.status == "Cancelled" else ("Overdue" if r.status == "Delivered" and r.credit_due_date and r.credit_due_date < date.today().isoformat() and r.balance > .005 else ("Due in 60 days" if r.status == "Delivered" else "Not delivered")), axis=1)
            st.subheader("Order register")
            order_columns = ["order_number","distributor","order_date","confirmation_status","payment_verification_status","delivered_date","credit_due_date","total_value","estimated_material_cost","required_advance","net_received","remaining_advance","balance","credit status"]
            show_table(money_columns(orders[order_columns], ["total_value","estimated_material_cost","required_advance","net_received","remaining_advance","balance"]), hide_index=True, width="stretch")
            st.subheader("Update an order")
            order_id = st.selectbox("Order", orders.id.tolist(), format_func=lambda value: f"{orders.loc[orders.id==value,'order_number'].iloc[0]} · {orders.loc[orders.id==value,'distributor'].iloc[0]}")
            selected_order = orders.loc[orders.id == order_id].iloc[0]
            received = float(selected_order.net_received)
            required_advance = float(selected_order.required_advance)
            payment_status = "Received and verified" if selected_order.advance_verified and received + .005 >= required_advance else ("Received · verification required" if received + .005 >= required_advance else "Awaiting full raw-material cost")
            p1,p2,p3,p4 = st.columns(4)
            p1.metric("Required raw-material advance", money(required_advance))
            p2.metric("Amount received", money(received))
            p3.metric("Remaining amount", money(max(0, required_advance-received)))
            p4.metric("Payment status", payment_status)
            breakdown = order_material_breakdown(int(order_id))
            st.markdown("#### Required material breakdown")
            if breakdown:
                breakdown_frame = pd.DataFrame(breakdown)
                show_table(money_columns(breakdown_frame, ["estimated_unit_cost","estimated_cost","purchased_cost"]), hide_index=True, width="stretch")
                short = breakdown_frame[breakdown_frame.shortage > 0]
                if not short.empty:
                    st.warning("Material shortages are shown against current stock. Review purchasing or allocation before production.")
            else:
                st.info("No material requirements are configured for this order's products.")
            if not bool(selected_order.advance_verified):
                if received + .005 < required_advance:
                    st.info(f"Order stays in Pending Confirmation until {money(max(0, required_advance-received))} more is received and verified.")
                elif st.button("Verify received raw-material advance", type="primary", key=f"verify_order_advance_{int(order_id)}"):
                    try:
                        verify_order_advance(int(order_id))
                        st.success("Full required raw-material cost verified. The order is eligible for Confirmed Production.")
                        st.rerun()
                    except BusinessError as exc:
                        st.error(str(exc))
            if int(order_id) in issue_map:
                st.error("This saved order status conflicts with the current payment-first rule. Review the payment record, then verify full receipt or return the order to Pending.")
                if st.button("Return order to Pending for manual review", key=f"return_pending_{int(order_id)}"):
                    try:
                        set_order_status(int(order_id), "Pending")
                        st.success("Order returned to Pending. Payment history was not changed.")
                        st.rerun()
                    except BusinessError as exc:
                        st.error(str(exc))
            if selected_order.status != "Cancelled":
                c1,c2,c3 = st.columns(3)
                status_options = ["Pending Confirmation","Confirmed Production","In Production","Delivered"]
                current_display = "Confirmed Production" if selected_order.status == "Confirmed" and selected_order.advance_verified else ("Pending Confirmation" if selected_order.status in {"Pending","Confirmed"} else selected_order.status)
                new_status_display = c1.selectbox("Status", status_options, index=status_options.index(current_display) if current_display in status_options else 0)
                delivered_date = c2.date_input("Delivery date", date.today(), key="order_delivery_date")
                if c3.button("Save status", type="primary"):
                    try:
                        new_status = {"Pending Confirmation":"Pending","Confirmed Production":"Confirmed"}.get(new_status_display,new_status_display)
                        set_order_status(int(order_id), new_status, delivered_date.isoformat())
                        st.success("Order status updated.")
                        st.rerun()
                    except BusinessError as exc:
                        st.error(str(exc))
                with st.expander("Record an order payment or refund"):
                    payment_type = st.selectbox("Payment type", ["Advance","Settlement"])
                    amount = st.number_input("Amount (₹)", min_value=.01, value=max(.01, float(selected_order.required_advance if payment_type == "Advance" else selected_order.balance)), step=100.0, key="order_payment_amount")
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
                if breakdown:
                    with st.expander("Record materials purchased or allocated to this order"):
                        tracking_material = st.selectbox("Material", [item["material_id"] for item in breakdown], format_func=lambda value: next(item["material"] for item in breakdown if item["material_id"] == value), key="tracking_material")
                        tracking_row = next(item for item in breakdown if item["material_id"] == tracking_material)
                        tc1,tc2,tc3 = st.columns(3)
                        purchased_qty = tc1.number_input("Purchased quantity", min_value=0.0, value=float(tracking_row["purchased_quantity"]), key="purchased_qty")
                        allocated_qty = tc2.number_input("Allocated quantity", min_value=0.0, value=float(tracking_row["allocated_quantity"]), key="allocated_qty")
                        purchased_cost = tc3.number_input("Actual material purchase cost (₹)", min_value=0.0, value=float(tracking_row["purchased_cost"]), key="purchased_cost")
                        tracking_note = st.text_input("Purchase/allocation note", key="tracking_note")
                        if st.button("Save material commitment", key="save_material_tracking"):
                            try:
                                save_order_material_tracking(int(order_id), int(tracking_material), purchased_qty, allocated_qty, purchased_cost, tracking_note)
                                st.success("Order material commitment saved.")
                                st.rerun()
                            except BusinessError as exc:
                                st.error(str(exc))
                if st.button("Cancel order using current policy", key="cancel_order"):
                    try:
                        refund = cancel_distributor_order(int(order_id), reason=cancel_reason)
                        st.success(f"Order cancelled. Refund due under the saved policy: {money(refund)}.")
                        st.rerun()
                    except BusinessError as exc:
                        st.error(str(exc))
            else:
                st.info(f"Cancellation review · purchased material cost {money(selected_order.cancellation_material_cost)} · proposed material adjustment {money(selected_order.cancellation_adjustment_amount)} · refund due for review {money(selected_order.cancellation_refund_due)}. No refund is issued automatically.")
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
            show_table(money_columns(detail, ["unit_price","estimated_material_cost"]), hide_index=True, width="stretch")
            payment_history = query_df("SELECT payment_date,payment_type,amount,method,reference FROM order_payments WHERE order_id=? ORDER BY payment_date DESC", (int(order_id),))
            show_table(money_columns(payment_history, ["amount"]), hide_index=True, width="stretch")
            status_history = query_df("SELECT changed_at,from_status,to_status,note FROM order_status_history WHERE order_id=? ORDER BY id DESC", (int(order_id),))
            st.caption("Order confirmation, production, delivery, and cancellation history")
            show_table(status_history, hide_index=True, width="stretch")
    with tab_production:
        st.subheader("Production commitments and material readiness")
        st.caption("An order stays in Pending Confirmation until its full estimated raw-material cost is received and manually verified. Confirmed Production is then available for a human to select.")
        if payment_issues:
            st.error("Orders below are excluded from production commitments until a person reviews and resolves the payment gate.")
            issue_frame = pd.DataFrame(payment_issues)
            show_table(money_columns(issue_frame[["order_number","distributor","status","required_advance","amount_received","remaining_amount","payment_status"]], ["required_advance","amount_received","remaining_amount"]), hide_index=True, width="stretch")
        pending_orders = query_df("""SELECT o.id,o.order_number,d.name distributor,o.estimated_material_cost AS required_advance,
            COALESCE(SUM(CASE WHEN p.payment_type='Refund' THEN -p.amount ELSE p.amount END),0) AS amount_received,
            o.advance_verified
            FROM distributor_orders o JOIN distributors d ON d.id=o.distributor_id
            LEFT JOIN order_payments p ON p.order_id=o.id WHERE o.status='Pending' GROUP BY o.id ORDER BY o.order_date,o.order_number""")
        if not pending_orders.empty:
            pending_orders["payment_status"] = pending_orders.apply(lambda row: "Received and verified" if row.advance_verified and row.amount_received + .005 >= row.required_advance else ("Awaiting verification" if row.amount_received + .005 >= row.required_advance else "Payment incomplete"), axis=1)
            st.markdown("**Pending confirmation**")
            show_table(money_columns(pending_orders[["order_number","distributor","required_advance","amount_received","payment_status"]], ["required_advance","amount_received"]), hide_index=True, width="stretch")
            pending_id = st.selectbox("Review pending order materials", pending_orders.id.tolist(), format_func=lambda value: f"{pending_orders.loc[pending_orders.id==value,'order_number'].iloc[0]} · {pending_orders.loc[pending_orders.id==value,'distributor'].iloc[0]}", key="pending_production_order")
            pending_breakdown = order_material_breakdown(int(pending_id))
            show_table(money_columns(pd.DataFrame(pending_breakdown), ["estimated_unit_cost","estimated_cost","purchased_cost"]), hide_index=True, width="stretch")
        else:
            st.success("No distributor orders are waiting for raw-material advance verification.")
        plan = get_production_plan()
        alerts = get_large_order_alerts()
        if alerts:
            st.warning(f"{len(alerts)} large order(s) need review. Large order threshold: {money(plan['large_order_threshold'])}.")
            alert_frame = pd.DataFrame([{**alert,"reasons":"; ".join(alert["reasons"])} for alert in alerts])
            show_table(money_columns(alert_frame, ["total_value","advance_required","advance_received"]), hide_index=True, width="stretch")
        else:
            st.success(f"No large-order confirmation or advance alerts at the current threshold of {money(plan['large_order_threshold'])}.")
        if plan["orders"]:
            st.markdown("**Confirmed production commitments**")
            show_table(money_columns(pd.DataFrame(plan["orders"]), ["total_value","advance_received"]), hide_index=True, width="stretch")
        else:
            st.info("No confirmed or in-production orders are ready for the production commitment view.")
        if plan["excluded_orders"]:
            st.warning("Some large orders are held out of the recommended commitment total until a person reviews their confirmation and advance.")
            show_table(pd.DataFrame(plan["excluded_orders"]), hide_index=True, width="stretch")
        st.markdown("**Material demand compared with available inventory**")
        stock_plan = pd.DataFrame(plan["materials"])
        show_table(stock_plan, hide_index=True, width="stretch")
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
            show_table(cancellations, hide_index=True, width="stretch")
    with tab_policy:
        with connect(DB_PATH) as con:
            settings = {
                "cancellation_refund_percent":100.0,
                "cancellation_fee":0.0,
                "large_order_threshold_inr":250000.0,
            }
            settings.update({row["setting_key"]:float(row["setting_value"]) for row in con.execute("SELECT setting_key,setting_value FROM business_settings")})
        st.markdown("Every new order requires the full estimated raw-material cost before production confirmation. Cancellation policy changes apply to new cancellations; existing orders keep their saved calculation.")
        with st.form("order_policy"):
            refund_percent = st.slider("Cancellation refund percentage of payments received", 0.0, 100.0, settings["cancellation_refund_percent"], 1.0)
            fee = st.number_input("Cancellation fee (₹)", min_value=0.0, value=settings["cancellation_fee"], step=100.0)
            large_threshold = st.number_input("Large-order review threshold (₹)", min_value=0.0, value=settings["large_order_threshold_inr"], step=25000.0)
            submit = st.form_submit_button("Save order policies", type="primary")
        if submit:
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
            show_table(money_columns(shown, ["amount"]), hide_index=True, width="stretch")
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
        show_table(money_columns(budgets, ["amount"]), hide_index=True, width="stretch")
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
            show_table(money_columns(report, ["planned","actual","variance"]), hide_index=True, width="stretch")
            budget_chart = px.bar(report, x="category", y=["planned","actual"], barmode="group", labels={"value":"Amount (₹)","category":"Category","variable":"Series"}, color_discrete_map={"planned":"#8eaaa2","actual":"#17816e"})
            budget_chart = format_inr_axis(budget_chart, list(report["planned"]) + list(report["actual"]))
            st.plotly_chart(budget_chart, width="stretch")
            overspent = report[report.actual > report.planned]
            if not overspent.empty:
                st.warning("Over budget: " + ", ".join(f"{row.category} by {money(row.actual-row.planned)}" for _, row in overspent.iterrows()))
