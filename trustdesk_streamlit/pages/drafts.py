import streamlit as st
from trustdesk_streamlit.utils.ui import show_error, human_time

def render(api):
    st.title("Response Drafts")
    tickets = show_error(api.tickets, limit=100, offset=0) or []
    if not tickets:
        st.info("No tickets available.")
        return
    ticket_id = st.selectbox("Ticket", [t.get("ticket_id") for t in tickets], format_func=lambda x: next((t.get("subject",x) for t in tickets if t.get("ticket_id")==x),x))
    with st.expander("Generate a response draft", expanded=False):
        with st.form("generate_draft"):
            tone = st.selectbox("Tone", ["professional","empathetic","concise"])
            instructions = st.text_area("Revision instructions (optional)", max_chars=1000)
            reason = st.selectbox("Generation reason", ["agent_requested","new_customer_message","ticket_context_changed","new_knowledge","draft_rejected"])
            submit = st.form_submit_button("Generate draft", type="primary")
        if submit:
            result = show_error(api.generate_draft, ticket_id, {"tone":tone,"revision_instructions":instructions.strip() or None,"regeneration_reason":reason})
            if result: st.success("Draft generated and persisted."); st.session_state["selected_draft_id"] = result.get("draft_id"); st.rerun()
    status = st.selectbox("Draft status", ["All","draft","approved","rejected","superseded"])
    summaries = show_error(api.ticket_drafts, ticket_id, None if status=="All" else status, 50, 0) or []
    if not summaries:
        st.info("No drafts for this ticket and status.")
        return
    draft_id = st.selectbox("Select draft", [d.get("draft_id") for d in summaries], index=next((i for i,d in enumerate(summaries) if d.get("draft_id")==st.session_state.get("selected_draft_id")),0))
    draft = show_error(api.draft, draft_id)
    if not draft: return
    st.divider()
    st.caption(f"Draft {draft.get('draft_id')} · {human_time(draft.get('created_at'))}")
    st.markdown(f"**Status:** `{draft.get('status','—')}` · **Response status:** `{draft.get('response_status','—')}`")
    if draft.get("escalation_recommended"):
        st.warning("This draft recommends human escalation.")
        for reason in draft.get("escalation_reasons") or []: st.write(f"- {reason}")
    st.subheader("Customer-facing response")
    base_text = draft.get("edited_draft_text") or draft.get("draft_text") or ""
    edited = st.text_area("Review and edit response", value=base_text, height=220, max_chars=12000, disabled=draft.get("status")!="draft")
    if draft.get("missing_information"):
        st.warning("Missing information")
        st.write(draft["missing_information"])
    if draft.get("reasoning_summary"):
        with st.expander("Reasoning summary"): st.write(draft["reasoning_summary"])
    st.subheader("Knowledge citations")
    citations = draft.get("citations") or []
    if citations:
        for c in citations:
            with st.container(border=True):
                st.markdown(f"**{c.get('file_name',c.get('source_document','Knowledge source'))}**")
                st.caption(f"Section: {c.get('section_title') or '—'} · Page: {c.get('page_number') or '—'}")
                st.write(c.get("excerpt",c.get("content","")))
                st.caption(f"Citation reference: {c.get('citation_id',c.get('chunk_id','—'))}")
    else: st.info("No citations were returned for this draft.")
    if draft.get("status")=="draft":
        st.divider()
        left,right = st.columns(2)
        if left.button("Approve draft", type="primary", width="stretch"):
            result = show_error(api.approve_draft, draft_id, edited)
            if result: st.success("Draft approved. No customer message was sent."); st.rerun()
        with right:
            with st.popover("Reject draft", width="stretch"):
                reason = st.text_area("Rejection reason", max_chars=2000)
                regenerate = st.checkbox("Request regeneration")
                if st.button("Confirm rejection", type="primary"):
                    if not reason.strip(): st.error("A rejection reason is required.")
                    else:
                        result = show_error(api.reject_draft, draft_id, reason.strip(), regenerate)
                        if result: st.success("Draft rejected."); st.rerun()
    else:
        st.info("This draft is no longer in draft status. Review actions are disabled.")
    st.caption("Approval persists the edited text through the documented approval endpoint. Approval does not send a customer-facing message.")
