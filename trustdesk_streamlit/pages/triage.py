import streamlit as st
from trustdesk_streamlit.utils.ui import show_error

def render(api):
    st.title("AI Triage")
    rows = show_error(api.tickets, limit=100, offset=0) or []
    if not rows:
        st.info("No tickets available.")
        return
    selected = st.selectbox("Select ticket", [r.get("ticket_id") for r in rows], format_func=lambda x: next((r.get("subject",x) for r in rows if r.get("ticket_id")==x),x))
    c1,c2 = st.columns(2)
    if c1.button("Run triage", type="primary", width="stretch"):
        with st.spinner("Running AI triage..."):
            result = show_error(api.run_triage, selected)
        if result: st.session_state["triage_result"] = result
    if c2.button("Load saved result", width="stretch"):
        result = show_error(api.get_triage, selected)
        if result: st.session_state["triage_result"] = result
    result = st.session_state.get("triage_result")
    if result and result.get("ticket_id")==selected:
        st.divider()
        a,b,c = st.columns(3)
        a.metric("Category", result.get("category","—"))
        b.metric("Model priority", result.get("model_priority","—"))
        c.metric("Final priority", result.get("priority","—"))
        a,b,c = st.columns(3)
        a.metric("Sentiment", result.get("sentiment","—"))
        b.metric("Decision confidence", result.get("decision_confidence","—"))
        c.metric("Escalation", "Required" if result.get("escalation_required") else "Not required")
        st.subheader("Summary")
        st.write(result.get("summary","—"))
        st.subheader("Intent and escalation")
        st.write(result.get("intent","—"))
        for reason in result.get("escalation_reasons") or []: st.warning(str(reason))
        st.subheader("Model confidence")
        confidence = result.get("model_confidence") or {}
        if confidence:
            for key,value in confidence.items():
                try: st.progress(max(0.0,min(1.0,float(value))), text=f"{key}: {float(value):.0%}")
                except (ValueError,TypeError): st.write(f"{key}: {value}")
        st.subheader("Evidence")
        for ev in result.get("evidence") or []:
            with st.container(border=True):
                st.write(ev if isinstance(ev,str) else ev.get("excerpt",ev.get("reason",str(ev))))
        with st.expander("Model and execution metadata"):
            st.json({k:result.get(k) for k in ("model_name","model_version","prompt_version","status","created_at","evidence_strength")})
        st.caption("Model recommendation and backend-normalized priority are displayed separately. Confidence values are not recalculated in the frontend.")
