import streamlit as st
from app.frontend_api import APIError
from trustdesk_streamlit.utils.ui import show_error

def render(api):
    st.title("Escalations")
    st.caption("Escalation visibility based on persisted triage results.")
    st.warning("The API contract does not define a dedicated escalation listing, assignment, or resolution endpoint. This page inspects triage results for tickets in the currently loaded ticket page.")
    tickets = show_error(api.tickets, limit=100, offset=0) or []
    escalated = []
    for ticket in tickets:
        tid = ticket.get("ticket_id")
        try:
            result = api.get_triage(tid)
        except APIError as error:
            if error.status_code == 404:
                continue
            st.error(str(error))
            st.stop()
        if result and result.get("escalation_required"):
            escalated.append((ticket,result))
    if not escalated:
        st.info("No escalations found among the currently loaded tickets with saved triage results.")
        return
    for ticket,result in escalated:
        with st.container(border=True):
            st.markdown(f"**{ticket.get('subject','Ticket')}**")
            st.caption(f"Ticket: {ticket.get('ticket_id')} · Priority: {result.get('priority','—')} · Confidence: {result.get('decision_confidence','—')}")
            for reason in result.get("escalation_reasons") or []: st.write(f"- {reason}")
            with st.expander("Triage details"): st.json(result)
