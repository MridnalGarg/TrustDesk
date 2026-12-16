import streamlit as st
from trustdesk_streamlit.utils.ui import show_error

def render(api):
    st.title("Customers")
    with st.expander("Create customer"):
        with st.form("new_customer"):
            external_id = st.text_input("External customer ID")
            name = st.text_input("Name")
            email = st.text_input("Email (optional)")
            submit = st.form_submit_button("Create customer", type="primary")
        if submit:
            result = show_error(api.create_customer, {"external_customer_id":external_id,"name":name,"email":email.strip() or None})
            if result: st.success("Customer created."); st.json(result); st.rerun()
    offset = st.number_input("Offset", min_value=0, step=50, value=0)
    rows = show_error(api.customers, limit=50, offset=int(offset)) or []
    query = st.text_input("Filter loaded customers", placeholder="Name, email or external ID")
    filtered = [r for r in rows if query.lower() in " ".join(str(r.get(k,"")) for k in ("name","email","external_customer_id")).lower()] if query else rows
    st.caption("Filtering is performed on the currently loaded page; the API contract does not document server-side search.")
    if filtered:
        st.dataframe(filtered, hide_index=True, alt="Customers returned by the API")
        ids = [r.get("customer_id") for r in filtered]
        chosen = st.selectbox("Customer detail", ids, format_func=lambda x: next((r.get("name",x) for r in filtered if r.get("customer_id")==x),x))
        detail = show_error(api.customer, chosen) if chosen else None
        if detail:
            st.json(detail)
            with st.expander("Edit customer"):
                with st.form("edit_customer"):
                    n = st.text_input("Name", detail.get("name",""))
                    e = st.text_input("Email", detail.get("email") or "")
                    save = st.form_submit_button("Save")
                if save:
                    updated = show_error(api.update_customer, chosen, {"name":n,"email":e.strip() or None})
                    if updated: st.success("Customer updated."); st.rerun()
    else: st.info("No customers found.")
