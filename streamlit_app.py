from __future__ import annotations

import json
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from urllib.parse import urlencode, urlsplit

import streamlit as st

from app.frontend_api import APIClient, APIError


ROOT = Path(__file__).resolve().parent
EVAL_DIR = ROOT / "app" / "evals"

st.set_page_config(
    page_title="TrustDesk support workspace",
    page_icon=":material/support_agent:",
    layout="wide",
)

st.session_state.setdefault(
    "api_base_url",
    os.environ.get("TRUSTDESK_API_URL", "http://127.0.0.1:8000"),
)
st.session_state.setdefault("access_token", None)
st.session_state.setdefault("auth_api_url", None)
st.session_state.setdefault("current_user", None)
st.session_state.setdefault("tickets", None)
st.session_state.setdefault("customers", None)
st.session_state.setdefault("orders_by_customer", {})
st.session_state.setdefault("ticket_context_by_id", {})
st.session_state.setdefault("selected_ticket_id", None)
st.session_state.setdefault("triage_by_ticket", {})
st.session_state.setdefault("triage_checked", set())
st.session_state.setdefault("citations_by_ticket", {})
st.session_state.setdefault("drafts_by_ticket", {})
st.session_state.setdefault("reviews_by_ticket", {})
st.session_state.setdefault("workspace_page", "Tickets")


def api_error_text(error: APIError) -> str:
    if error.status_code == 401:
        return "Your session has expired. Sign in again to continue."
    return str(error)


def finish_sign_in(base_url: str, token: str) -> None:
    user = APIClient(base_url, token).get("/api/v1/auth/me")
    st.session_state.access_token = token
    st.session_state.auth_api_url = base_url
    st.session_state.current_user = user
    st.session_state.tickets = None
    st.session_state.customers = None
    st.session_state.orders_by_customer = {}
    st.session_state.ticket_context_by_id = {}
    st.session_state.triage_by_ticket = {}
    st.session_state.triage_checked = set()


with st.sidebar:
    st.title("TrustDesk")
    base_url = st.text_input(
        "API base URL",
        key="api_base_url",
        help="The FastAPI server address, for example http://127.0.0.1:8000.",
    ).strip().rstrip("/")
    st.caption("Support operations workspace")

if st.session_state.access_token and base_url != st.session_state.auth_api_url:
    st.session_state.access_token = None
    st.session_state.current_user = None
    st.warning("The API address changed. Sign in to the selected server.")

if not base_url:
    st.error("Enter the API base URL to continue.")
    st.stop()
parsed_base_url = urlsplit(base_url)
if parsed_base_url.scheme not in {"http", "https"} or not parsed_base_url.netloc:
    st.error("Enter a valid HTTP or HTTPS API base URL.")
    st.stop()

if not st.session_state.access_token:
    st.title("Welcome to TrustDesk")
    st.write("Sign in to review support tickets and assist your customers.")
    sign_in_tab, create_account_tab = st.tabs(["Sign in", "Create account"])

    with sign_in_tab:
        with st.form("sign_in_form"):
            email = st.text_input("Email address", autocomplete="email")
            password = st.text_input(
                "Password",
                type="password",
                autocomplete="current-password",
            )
            sign_in = st.form_submit_button(
                "Sign in",
                type="primary",
                icon=":material/login:",
            )
        if sign_in:
            try:
                token_response = APIClient(base_url).post(
                    "/api/v1/auth/token",
                    {"email": email, "password": password},
                )
                finish_sign_in(base_url, token_response["access_token"])
            except APIError as error:
                st.error(api_error_text(error))
            else:
                st.rerun()

    with create_account_tab:
        with st.form("create_account_form"):
            full_name = st.text_input("Full name")
            tenant_name = st.text_input("Workspace name")
            new_email = st.text_input("Work email", autocomplete="email")
            new_password = st.text_input(
                "Password",
                type="password",
                autocomplete="new-password",
                help="Use at least 8 characters.",
            )
            register = st.form_submit_button(
                "Create account",
                type="primary",
                icon=":material/person_add:",
            )
        if register:
            try:
                APIClient(base_url).post(
                    "/api/v1/auth/register",
                    {
                        "email": new_email,
                        "password": new_password,
                        "full_name": full_name,
                        "tenant_name": tenant_name,
                    },
                )
                token_response = APIClient(base_url).post(
                    "/api/v1/auth/token",
                    {"email": new_email, "password": new_password},
                )
                finish_sign_in(base_url, token_response["access_token"])
            except APIError as error:
                st.error(api_error_text(error))
            else:
                st.rerun()
    st.stop()

client = APIClient(base_url, st.session_state.access_token)
with st.sidebar:
    user = st.session_state.current_user or {}
    st.write(f"Signed in as **{user.get('full_name', 'Support agent')}**")
    st.caption(user.get("tenant_name", ""))
    if st.button("Sign out", icon=":material/logout:"):
        for key in (
            "access_token",
            "auth_api_url",
            "current_user",
            "tickets",
            "customers",
            "orders_by_customer",
            "ticket_context_by_id",
            "selected_ticket_id",
            "triage_by_ticket",
            "triage_checked",
            "citations_by_ticket",
            "drafts_by_ticket",
            "reviews_by_ticket",
        ):
            st.session_state[key] = None
        st.rerun()

st.title("Support workspace", icon=":material/support_agent:")
st.caption("Review customer context, triage tickets, and prepare a response.")
page = st.segmented_control(
    "Workspace view",
    ["Tickets", "Evaluations"],
    key="workspace_page",
    label_visibility="collapsed",
)

if page == "Evaluations":
    st.header("Evaluation results", icon=":material/analytics:")
    st.caption("Saved local reports from the project evaluation runs.")

    knowledge_report_path = EVAL_DIR / "evaluation_report.json"
    triage_report_path = EVAL_DIR / "triage_evaluation_report.json"

    def read_report(path: Path) -> tuple[dict[str, Any] | None, str | None]:
        try:
            with path.open(encoding="utf-8") as report_file:
                report = json.load(report_file)
        except FileNotFoundError:
            return None, "No saved report yet."
        except json.JSONDecodeError as error:
            return None, f"Report JSON is invalid: {error}"
        if not isinstance(report, dict):
            return None, "Report has an unexpected format."
        return report, None

    knowledge_report, knowledge_error = read_report(knowledge_report_path)
    triage_report, triage_error = read_report(triage_report_path)

    knowledge_col, triage_col = st.columns(2)
    with knowledge_col.container(border=True, height="stretch"):
        st.subheader("Knowledge retrieval")
        if knowledge_error:
            st.info(knowledge_error)
        else:
            st.metric("Cases passed", f"{knowledge_report.get('passed_cases', 0)} / {knowledge_report.get('total_cases', 0)}")
            metric_cols = st.columns(3)
            metric_cols[0].metric("Precision@k", f"{knowledge_report.get('precision_at_k', 0):.0%}")
            metric_cols[1].metric("Recall@k", f"{knowledge_report.get('recall_at_k', 0):.0%}")
            metric_cols[2].metric("MRR", f"{knowledge_report.get('mrr', 0):.2f}")
            st.caption(f"Top {knowledge_report.get('top_k', '—')} retrieved results per query")

    with triage_col.container(border=True, height="stretch"):
        st.subheader("Ticket triage")
        if triage_error:
            st.info(triage_error)
        else:
            cases = triage_report.get("cases", [])
            completed_cases = [
                case for case in cases
                if isinstance(case, dict) and "matches" in case
            ]
            total = triage_report.get("total_cases", len(cases))
            if completed_cases:
                passed = triage_report.get(
                    "passed_cases",
                    sum(bool(case.get("passed")) for case in completed_cases),
                )
                st.metric("Cases passed", f"{passed} / {total}")
                for field, accuracy in triage_report.get("field_accuracy", {}).items():
                    st.caption(f"{field.replace('_', ' ').capitalize()}: {accuracy:.0%}")
            else:
                st.info(
                    "No completed triage run is recorded yet. "
                    "The saved file currently contains evaluation labels only."
                )
                st.caption(f"{total} prepared evaluation cases")

    for title, report in (
        ("Knowledge retrieval cases", knowledge_report),
        ("Ticket triage cases", triage_report),
    ):
        if report:
            with st.expander(title, icon=":material/description:"):
                for case in report.get("cases", []):
                    if not isinstance(case, dict):
                        continue
                    case_name = case.get("id", "Evaluation case")
                    with st.container(border=True):
                        st.markdown(f"**{case_name}**")
                        if "passed" in case:
                            st.badge(
                                "Passed" if case["passed"] else "Needs review",
                                color="green" if case["passed"] else "orange",
                            )
                        if "matches" in case:
                            for field, matched in case["matches"].items():
                                st.caption(
                                    f"{field.replace('_', ' ').capitalize()}: "
                                    f"{'match' if matched else 'mismatch'}"
                                )
                        elif case.get("status"):
                            st.caption(f"Status: {case['status']}")
                        if case.get("error_code"):
                            st.error(f"Evaluation error: {case['error_code']}")
else:
    if st.session_state.tickets is None:
        with st.spinner("Loading your ticket queue…"):
            try:
                st.session_state.tickets = client.get(
                    "/api/v1/tickets?limit=100"
                )
            except APIError as error:
                st.error(api_error_text(error))
                st.stop()
    if st.session_state.customers is None:
        try:
            st.session_state.customers = client.get(
                "/api/v1/customers?limit=100"
            )
        except APIError as error:
            st.error(api_error_text(error))
            st.stop()

    st.subheader("Customer context")
    with st.expander("Add a customer", icon=":material/person_add:"):
        with st.form("create_customer_form"):
            external_customer_id = st.text_input("External customer ID")
            customer_name = st.text_input("Customer name")
            customer_email = st.text_input("Email address (optional)")
            create_customer = st.form_submit_button(
                "Create customer",
                icon=":material/person_add:",
            )
        if create_customer:
            try:
                customer = client.post(
                    "/api/v1/customers",
                    {
                        "external_customer_id": external_customer_id,
                        "name": customer_name,
                        "email": customer_email or None,
                    },
                )
            except APIError as error:
                st.error(api_error_text(error))
            else:
                st.session_state.customers.append(customer)
                st.success(f"Customer {customer['name']} created.")

    customers = st.session_state.customers
    if customers:
        customer_by_id = {customer["customer_id"]: customer for customer in customers}
        customer_ids = list(customer_by_id)
        with st.expander("Open a new ticket", icon=":material/add:"):
            selected_customer_id = st.selectbox(
                "Customer",
                customer_ids,
                format_func=lambda customer_id: (
                    f"{customer_by_id[customer_id]['name']} · "
                    f"{customer_by_id[customer_id].get('email') or 'no email'}"
                ),
                key="new_ticket_customer",
            )
            try:
                if selected_customer_id not in st.session_state.orders_by_customer:
                    st.session_state.orders_by_customer[selected_customer_id] = client.get(
                        "/api/v1/orders?"
                        + urlencode({"customer_id": selected_customer_id, "limit": 100})
                    )
                customer_orders = st.session_state.orders_by_customer[selected_customer_id]
            except APIError as error:
                st.error(api_error_text(error))
                customer_orders = []
            order_by_id = {order["order_id"]: order for order in customer_orders}
            with st.form("create_ticket_form"):
                new_subject = st.text_input("Subject")
                new_body = st.text_area("Customer message", height=120)
                new_channel = st.selectbox(
                    "Channel",
                    ["email", "chat", "phone", "web"],
                )
                order_choices = [None, *order_by_id]
                new_order_id = st.selectbox(
                    "Linked order (optional)",
                    order_choices,
                    format_func=lambda order_id: (
                        "No linked order"
                        if order_id is None
                        else (
                            f"{order_by_id[order_id]['external_order_id']} · "
                            f"{order_by_id[order_id]['status']}"
                        )
                    ),
                )
                create_ticket = st.form_submit_button(
                    "Create ticket",
                    type="primary",
                    icon=":material/add:",
                )
            if create_ticket:
                try:
                    ticket = client.post(
                        "/api/v1/tickets",
                        {
                            "customer_id": selected_customer_id,
                            "order_id": new_order_id,
                            "channel": new_channel,
                            "subject": new_subject,
                            "body": new_body,
                        },
                    )
                except APIError as error:
                    st.error(api_error_text(error))
                else:
                    st.session_state.tickets.insert(0, ticket)
                    st.session_state.selected_ticket_id = ticket["ticket_id"]
                    st.session_state.ticket_picker = ticket["ticket_id"]
                    st.success("Ticket created and added to the queue.")
    else:
        st.info("Create a customer before opening a ticket.")

    st.header("Ticket queue", icon=":material/inbox:")
    refresh_col, filter_col = st.columns([1, 3], vertical_alignment="bottom")
    with refresh_col:
        refresh_tickets = st.button(
            "Refresh queue",
            icon=":material/refresh:",
        )
    with filter_col:
        ticket_search = st.text_input(
            "Search tickets",
            placeholder="Search subject, message, or status",
            type="search",
        )
    if refresh_tickets:
        try:
            st.session_state.tickets = client.get(
                "/api/v1/tickets?limit=100"
            )
            st.session_state.ticket_context_by_id = {}
            st.session_state.orders_by_customer = {}
            st.session_state.triage_by_ticket = {}
            st.session_state.triage_checked = set()
        except APIError as error:
            st.error(api_error_text(error))

    tickets = st.session_state.tickets or []
    matching_tickets = [
        ticket
        for ticket in tickets
        if ticket_search.casefold() in " ".join(
            str(ticket.get(field, ""))
            for field in ("subject", "body", "status")
        ).casefold()
    ]

    if not matching_tickets:
        st.info("No tickets match this search. Create a ticket or clear the search.")
        st.stop()

    ticket_by_id = {ticket["ticket_id"]: ticket for ticket in matching_tickets}
    ticket_ids = list(ticket_by_id)
    current_ticket_id = st.session_state.get("ticket_picker")
    if current_ticket_id not in ticket_by_id:
        current_ticket_id = ticket_ids[0]
        st.session_state.ticket_picker = current_ticket_id
    selected_ticket_id = st.selectbox(
        "Select a ticket",
        ticket_ids,
        format_func=lambda ticket_id: (
            f"{ticket_by_id[ticket_id]['subject']} · "
            f"{ticket_by_id[ticket_id]['status']} · "
            f"{ticket_by_id[ticket_id]['channel']}"
        ),
        key="ticket_picker",
    )
    st.session_state.selected_ticket_id = selected_ticket_id

    if selected_ticket_id not in st.session_state.ticket_context_by_id:
        try:
            ticket = client.get(f"/api/v1/tickets/{selected_ticket_id}")
            customer = client.get(
                f"/api/v1/customers/{ticket['customer_id']}"
            )
            history = client.get(
                f"/api/v1/tickets/{selected_ticket_id}/history"
            )
            linked_order = (
                client.get(f"/api/v1/orders/{ticket['order_id']}")
                if ticket.get("order_id")
                else None
            )
        except APIError as error:
            st.error(api_error_text(error))
            st.stop()
        st.session_state.ticket_context_by_id[selected_ticket_id] = {
            "ticket": ticket,
            "customer": customer,
            "history": history,
            "linked_order": linked_order,
        }
    ticket_context = st.session_state.ticket_context_by_id[selected_ticket_id]
    ticket = ticket_context["ticket"]
    customer = ticket_context["customer"]
    history = ticket_context["history"]
    linked_order = ticket_context["linked_order"]

    if selected_ticket_id not in st.session_state.triage_checked:
        try:
            triage_result = client.get(
                f"/api/v1/tickets/{selected_ticket_id}/triage"
            )
        except APIError as error:
            if error.status_code != 404:
                st.error(api_error_text(error))
            triage_result = None
        st.session_state.triage_by_ticket[selected_ticket_id] = triage_result
        st.session_state.triage_checked.add(selected_ticket_id)

    st.header(ticket["subject"], icon=":material/confirmation_number:")
    status_col, channel_col, created_col = st.columns(3)
    status_col.metric("Status", ticket["status"])
    channel_col.metric("Channel", ticket["channel"])
    created_col.metric("Created", ticket["created_at"][:10])
    st.write(ticket["body"])

    customer_col, order_col = st.columns(2)
    with customer_col.container(border=True, height="stretch"):
        st.subheader("Customer")
        st.write(f"**{customer['name']}**")
        st.caption(customer.get("email") or "No email address")
        st.caption(f"Customer ID: {customer['external_customer_id']}")
    with order_col.container(border=True, height="stretch"):
        st.subheader("Linked order")
        if linked_order:
            st.write(f"**{linked_order['external_order_id']}**")
            st.caption(f"Status: {linked_order['status']}")
            st.caption(f"Order ID: {linked_order['order_id']}")
        else:
            st.caption("No order is linked to this ticket.")
            if st.button(
                "Create and link an order",
                icon=":material/add:",
                key=f"create_order_open_{selected_ticket_id}",
            ):
                st.session_state[f"show_create_order_{selected_ticket_id}"] = True

    if st.session_state.get(f"show_create_order_{selected_ticket_id}"):
        with st.form(f"create_order_form_{selected_ticket_id}"):
            external_order_id = st.text_input("External order ID")
            order_status = st.text_input("Order status", value="processing")
            save_order = st.form_submit_button(
                "Create and link order",
                type="primary",
            )
        if save_order:
            try:
                order = client.post(
                    "/api/v1/orders",
                    {
                        "customer_id": ticket["customer_id"],
                        "external_order_id": external_order_id,
                        "status": order_status,
                    },
                )
            except APIError as error:
                st.error(api_error_text(error))
            else:
                try:
                    updated_ticket = client.patch(
                        f"/api/v1/tickets/{selected_ticket_id}",
                        {"order_id": order["order_id"]},
                    )
                except APIError as error:
                    st.error(
                        "The order was created, but it could not be linked to "
                        f"this ticket: {api_error_text(error)}"
                    )
                else:
                    st.session_state.tickets = [
                        updated_ticket if item["ticket_id"] == selected_ticket_id else item
                        for item in st.session_state.tickets
                    ]
                    ticket_context["ticket"] = updated_ticket
                    ticket_context["linked_order"] = order
                    st.session_state.orders_by_customer.setdefault(
                        ticket["customer_id"],
                        [],
                    ).append(order)
                    st.session_state[f"show_create_order_{selected_ticket_id}"] = False
                    st.success("Order created and linked to this ticket.")
                    st.rerun()

    triage = st.session_state.triage_by_ticket.get(selected_ticket_id)
    triage_button_col, citation_button_col, draft_button_col = st.columns(3)
    with triage_button_col:
        run_triage = st.button(
            "Run triage",
            type="primary",
            icon=":material/psychology:",
            key=f"run_triage_{selected_ticket_id}",
        )
    with citation_button_col:
        find_citations = st.button(
            "Find knowledge citations",
            icon=":material/library_books:",
            key=f"find_citations_{selected_ticket_id}",
        )
    with draft_button_col:
        generate_draft = st.button(
            "Generate reply draft",
            icon=":material/edit_note:",
            disabled=triage is None,
            key=f"generate_draft_{selected_ticket_id}",
        )

    if run_triage:
        with st.spinner("Running ticket triage…"):
            try:
                triage = client.post(
                    f"/api/v1/tickets/{selected_ticket_id}/triage",
                    {},
                )
            except APIError as error:
                st.error(api_error_text(error))
            else:
                st.session_state.triage_by_ticket[selected_ticket_id] = triage
                st.session_state.triage_checked.add(selected_ticket_id)
                st.session_state.citations_by_ticket.pop(selected_ticket_id, None)
                st.session_state.drafts_by_ticket.pop(selected_ticket_id, None)
                st.rerun()

    if find_citations:
        query = f"{ticket['subject']}\n{ticket['body']}"[:1000]
        if len(query.strip()) < 2:
            st.warning("Add more ticket detail before searching knowledge.")
        else:
            with st.spinner("Searching the knowledge base…"):
                try:
                    citation_response = client.post(
                        "/api/v1/knowledge/search",
                        {"query": query, "limit": 5},
                    )
                except APIError as error:
                    st.error(api_error_text(error))
                else:
                    st.session_state.citations_by_ticket[selected_ticket_id] = (
                        citation_response.get("results", [])
                    )
                    st.rerun()

    if generate_draft and triage:
        st.session_state.drafts_by_ticket[selected_ticket_id] = (
            f"Hi {customer['name']},\n\n"
            f'Thank you for reaching out about "{ticket["subject"]}". '
            "I've reviewed your message and am checking the details. "
            "I'll follow up with the next steps shortly.\n\n"
            "Best,\nTrustDesk Support"
        )

    triage = st.session_state.triage_by_ticket.get(selected_ticket_id)
    st.subheader("Triage and evidence", divider="gray")
    if triage:
        triage_metrics = st.columns(4)
        triage_metrics[0].metric("Priority", triage["priority"].replace("_", " ").title())
        triage_metrics[1].metric(
            "Decision confidence",
            triage["decision_confidence"].title(),
        )
        triage_metrics[2].metric(
            "Evidence coverage",
            f"{triage['evidence_strength']['coverage']:.0%}",
            help="Coverage of grounded fields, not a probability.",
        )
        triage_metrics[3].metric(
            "Escalation",
            "Required" if triage["escalation_required"] else "Not required",
        )
        st.write(triage["summary"])
        st.caption(
            f"{triage['category'].replace('_', ' ').title()} · "
            f"{triage['intent'].replace('_', ' ').title()} · "
            f"{triage['sentiment'].title()}"
        )
        if triage.get("evidence"):
            st.markdown("**Ticket evidence**")
            for evidence in triage["evidence"]:
                with st.container(border=True):
                    st.markdown(f"**{evidence['field'].replace('_', ' ').title()}**")
                    st.write(f"“{evidence['excerpt']}”")
                    st.caption(evidence["reason"])
        else:
            st.info("No exact ticket excerpts were returned as evidence.")
    else:
        st.info("Run triage to see a summary, priority, evidence, and escalation signals.")

    if triage and triage.get("escalation_required"):
        st.subheader("Sensitive action review", divider="gray")
        st.warning(
            "Triage recommends escalation. Review the reasons before deciding. "
            "This review is saved only for this browser session; the API does not "
            "currently execute or persist escalation approvals.",
            icon=":material/verified_user:",
        )
        for reason in triage.get("escalation_reasons", []):
            st.markdown(f"- {reason}")
        review = st.session_state.reviews_by_ticket.get(selected_ticket_id)
        if review:
            st.success(
                f"Session review: {review['decision']} "
                f"at {review['reviewed_at']}."
            )
        else:
            approve_col, hold_col = st.columns(2)
            if approve_col.button(
                "Approve escalation",
                type="primary",
                icon=":material/arrow_circle_up:",
                key=f"approve_escalation_{selected_ticket_id}",
            ):
                st.session_state.reviews_by_ticket[selected_ticket_id] = {
                    "decision": "approved",
                    "reviewed_at": datetime.now(timezone.utc).isoformat(timespec="minutes"),
                }
                st.rerun()
            if hold_col.button(
                "Keep in current queue",
                icon=":material/pause_circle:",
                key=f"hold_escalation_{selected_ticket_id}",
            ):
                st.session_state.reviews_by_ticket[selected_ticket_id] = {
                    "decision": "held",
                    "reviewed_at": datetime.now(timezone.utc).isoformat(timespec="minutes"),
                }
                st.rerun()

    citation_results = st.session_state.citations_by_ticket.get(selected_ticket_id)
    if citation_results is not None:
        st.subheader("Knowledge citations", divider="gray")
        if citation_results:
            for citation in citation_results:
                with st.container(border=True):
                    st.markdown(f"**{citation['file_name']}**")
                    location = [
                        f"Page {citation['page_number']}"
                        if citation.get("page_number")
                        else None,
                        citation.get("section_title"),
                    ]
                    st.caption(" · ".join(item for item in location if item) or "Source passage")
                    st.write(citation["content"])
                    st.caption(f"Relevance score: {citation['relevance_score']:.3f}")
        else:
            st.info("No matching knowledge passages were found.")

    if triage:
        st.subheader("Reply draft", divider="gray")
        st.caption(
            "Editable starter template, not an AI-generated response. "
            "Review it and verify any facts before use."
        )
        draft = st.session_state.drafts_by_ticket.get(selected_ticket_id)
        if draft:
            draft_key = f"draft_text_{selected_ticket_id}"
            if generate_draft:
                st.session_state.pop(draft_key, None)
            st.session_state.setdefault(draft_key, draft)
            st.text_area(
                "Draft response",
                key=draft_key,
                height=180,
            )
            st.session_state.drafts_by_ticket[selected_ticket_id] = (
                st.session_state[draft_key]
            )
        else:
            st.caption("Generate a starter draft after reviewing the triage result.")

    with st.expander("Ticket activity", icon=":material/history:"):
        if history:
            for activity in reversed(history):
                event = activity["activity_type"].replace("_", " ").title()
                timestamp = activity["created_at"].replace("T", " ")[:16]
                with st.container(border=True):
                    st.markdown(f"**{event}** · {timestamp}")
                    if activity.get("content"):
                        st.write(activity["content"])
                    if activity.get("new_status"):
                        st.caption(
                            f"Status: {activity.get('old_status') or '—'} "
                            f"→ {activity['new_status']}"
                        )
        else:
            st.caption("No activity has been recorded for this ticket yet.")
