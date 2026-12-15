import streamlit as st
from trustdesk_streamlit.utils.ui import show_error

def render(api):
    st.title("Overview")
    st.caption("Operational snapshot from the currently loaded API records.")
    tickets = show_error(api.tickets, limit=100, offset=0)
    customers = show_error(api.customers, limit=100, offset=0)
    orders = show_error(api.orders, limit=100, offset=0)
    if tickets is None: tickets = []
    if customers is None: customers = []
    if orders is None: orders = []
    c1,c2,c3,c4 = st.columns(4)
    c1.metric("Tickets loaded", len(tickets))
    c2.metric("Customers loaded", len(customers))
    c3.metric("Orders loaded", len(orders))
    c4.metric("Open tickets in loaded page", sum(1 for x in tickets if str(x.get("status","")).lower()=="open"))
    st.info("These are counts from up to 100 records per endpoint, not tenant-wide totals. The API contract does not define an aggregate dashboard endpoint or personal ticket assignment metrics.")
    st.subheader("Recent tickets")
    if tickets:
        st.dataframe(
            [
                {key: ticket.get(key) for key in ("ticket_id", "subject", "channel", "status", "created_at")}
                for ticket in tickets[:10]
            ],
            hide_index=True,
            alt="Most recent tickets returned by the API",
        )
    else:
        st.info("No tickets returned, or the ticket endpoint is unavailable.")
