from typing import Any

import streamlit as st
from trustdesk_streamlit.utils.ui import show_error, human_time


def _activity_actor(item: dict[str, Any]) -> str:
    return {
        "customer": "Customer",
        "agent": "Agent",
    }.get(item.get("actor_type"), "System")


def _activity_summary(item: dict[str, Any]) -> str:
    activity_type = item.get("activity_type")

    if activity_type == "created":
        return "Ticket created"

    if activity_type == "status_changed":
        old_status = item.get("old_status")
        new_status = item.get("new_status")
        if old_status and new_status:
            return f"Status changed from {old_status} to {new_status}"
        return "Ticket status changed"

    if activity_type == "ticket_updated":
        details = item.get("details")
        if isinstance(details, dict) and details:
            fields = ", ".join(
                str(field).replace("_", " ").title()
                for field in details
            )
            return f"Ticket updated: {fields}"
        return "Ticket updated"

    if isinstance(activity_type, str) and activity_type:
        return activity_type.replace("_", " ").capitalize()
    return "Activity recorded"


def render(api):
    st.title("Tickets")
    with st.expander("Create ticket"):
        customers = show_error(api.customers, limit=100, offset=0) or []
        if not customers: st.warning("Create a customer before creating a ticket.")
        else:
            options = {f"{c.get('name')} · {c.get('external_customer_id')}": c.get("customer_id") for c in customers}
            with st.form("create_ticket"):
                customer_label = st.selectbox("Customer", list(options))
                order_id = st.text_input("Order UUID (optional)")
                channel = st.selectbox("Channel", ["email","chat","phone","web"])
                subject = st.text_input("Subject")
                body = st.text_area("Description")
                submitted = st.form_submit_button("Create ticket", type="primary")
            if submitted:
                payload = {"customer_id": options[customer_label], "order_id": order_id.strip() or None, "channel": channel, "subject": subject, "body": body}
                result = show_error(api.create_ticket, payload)
                if result:
                    st.success("Ticket created.")
                    st.json(result)
                    st.rerun()
    st.divider()
    f1,f2,f3 = st.columns(3)
    status = f1.selectbox("Status", ["All","open","in_progress","resolved","closed"])
    channel = f2.selectbox("Channel", ["All","email","chat","phone","web"])
    page = f3.number_input("Offset", min_value=0, step=50, value=0)
    rows = show_error(api.tickets, limit=50, offset=int(page), status=None if status=="All" else status, channel=None if channel=="All" else channel) or []
    st.caption(f"{len(rows)} tickets returned in this page")
    if rows:
        st.dataframe(
            [
                {
                    key: row.get(key)
                    for key in ("ticket_id", "subject", "customer_id", "order_id", "channel", "status", "created_at")
                }
                for row in rows
            ],
            hide_index=True,
            alt="Support tickets returned by the API",
        )
        ids = [r.get("ticket_id") for r in rows]
        selected = st.selectbox("Open ticket", ids, format_func=lambda x: next((r.get("subject",x) for r in rows if r.get("ticket_id")==x),x))
        if selected:
            detail = show_error(api.ticket, selected)
            if detail:
                st.subheader(detail.get("subject","Ticket detail"))
                st.write(detail.get("body",""))
                a,b = st.columns(2)
                a.write(f"**Status:** {detail.get('status','—')}")
                b.write(f"**Channel:** {detail.get('channel','—')}")
                with st.expander("Update ticket"):
                    with st.form(f"update_{selected}"):
                        new_status = st.selectbox("Status", ["open","in_progress","resolved","closed"], index=["open","in_progress","resolved","closed"].index(detail.get("status")) if detail.get("status") in ["open","in_progress","resolved","closed"] else 0)
                        new_subject = st.text_input("Subject", detail.get("subject",""))
                        save = st.form_submit_button("Save changes")
                    if save:
                        updated = show_error(api.update_ticket, selected, {"status":new_status,"subject":new_subject})
                        if updated: st.success("Ticket updated."); st.rerun()
                st.subheader("Conversation and activity")
                history = show_error(api.ticket_history, selected) or []
                messages = [
                    item
                    for item in history
                    if item.get("activity_type") == "message"
                ]
                activities = [
                    item
                    for item in history
                    if item.get("activity_type") != "message"
                ]
                conversation_column, activity_column = st.columns([3, 2])
                with conversation_column:
                    st.markdown("#### Conversation")
                    if messages:
                        for item in messages:
                            actor_type = item.get("actor_type")
                            actor = {
                                "customer": "Customer",
                                "agent": "Agent",
                            }.get(actor_type, "Unknown sender")
                            speaker = "user" if actor_type == "customer" else "assistant"
                            with st.chat_message(speaker):
                                st.caption(
                                    f"{actor} · "
                                    f"{human_time(item.get('created_at'))}"
                                )
                                st.write(item.get("content") or "Message content unavailable")
                    else:
                        st.info("No conversation messages recorded yet.")

                    with st.form(f"message_{selected}"):
                        message = st.text_area("Add agent message to ticket history")
                        send = st.form_submit_button("Record agent message")
                with activity_column:
                    st.markdown("#### Activity")
                    if activities:
                        for item in activities:
                            st.caption(
                                f"{_activity_actor(item)} · "
                                f"{human_time(item.get('created_at'))}"
                            )
                            st.write(_activity_summary(item))
                    else:
                        st.info("No activity recorded yet.")
                if send and message.strip():
                    result = show_error(api.add_message, selected, message.strip())
                    if result:
                        st.success("Agent message activity recorded.")
                        st.warning("The supplied API contract documents activity creation, not confirmed outbound delivery through a messaging provider.")
                        st.rerun()
    else:
        st.info("No tickets found for these filters.")
