import streamlit as st
from trustdesk_streamlit.utils.ui import show_error

def render(api):
    st.title("Orders")
    customers = show_error(api.customers, limit=100, offset=0) or []
    with st.expander("Create order"):
        if not customers: st.info("Create a customer before creating an order.")
        else:
            mapping = {f"{c.get('name')} · {c.get('external_customer_id')}":c.get("customer_id") for c in customers}
            with st.form("new_order"):
                customer = st.selectbox("Customer", list(mapping))
                external = st.text_input("External order ID")
                status_new = st.text_input("Status", "pending")
                submit = st.form_submit_button("Create order", type="primary")
            if submit:
                result = show_error(api.create_order, {"customer_id":mapping[customer],"external_order_id":external,"status":status_new})
                if result: st.success("Order created."); st.json(result); st.rerun()
    a,b = st.columns(2)
    status = a.text_input("Exact status filter")
    offset = b.number_input("Offset", min_value=0, step=50, value=0)
    rows = show_error(api.orders, limit=50, offset=int(offset), status=status.strip() or None) or []
    if rows:
        st.dataframe(rows, hide_index=True, alt="Orders returned by the API")
        selected = st.selectbox("Order detail", [r.get("order_id") for r in rows])
        if selected:
            detail = show_error(api.order, selected)
            if detail: st.json(detail)
    else: st.info("No orders found.")
