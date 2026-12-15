from __future__ import annotations

import os
from collections.abc import Callable
from urllib.parse import urlsplit

import streamlit as st

from app.frontend_api import APIClient, APIError
from app.frontend_state import reset_workspace_cache
from trustdesk_streamlit.pages import (
    customers,
    dashboard,
    drafts,
    escalations,
    knowledge,
    orders,
    tickets,
    triage,
)


_PAGE_DEFINITIONS = (
    (
        "Overview",
        "dashboard",
        ":material/dashboard:",
        "A snapshot of customers, orders, and recent tickets from the loaded API records.",
        dashboard.render,
    ),
    (
        "Tickets",
        "tickets",
        ":material/inbox:",
        "Filter, review, update, and record activity for support tickets.",
        tickets.render,
    ),
    (
        "Customers",
        "customers",
        ":material/group:",
        "Browse customer records, update details, and create customers.",
        customers.render,
    ),
    (
        "Orders",
        "orders",
        ":material/shopping_bag:",
        "Browse and create customer orders using the documented order API.",
        orders.render,
    ),
    (
        "Knowledge base",
        "knowledge",
        ":material/library_books:",
        "Upload knowledge documents and search indexed passages.",
        knowledge.render,
    ),
    (
        "AI triage",
        "triage",
        ":material/psychology:",
        "Run or inspect persisted ticket triage results and their evidence.",
        triage.render,
    ),
    (
        "Response drafts",
        "response-drafts",
        ":material/edit_note:",
        "Generate, review, edit, approve, or reject ticket response drafts.",
        drafts.render,
    ),
    (
        "Escalations",
        "escalations",
        ":material/priority_high:",
        "Review escalation recommendations in saved triage results.",
        escalations.render,
    ),
)


def _client(base_url: str, token: str | None = None) -> APIClient:
    return APIClient(base_url, token)


def _finish_sign_in(base_url: str, token: str) -> None:
    user = _client(base_url, token).me()
    st.session_state.access_token = token
    st.session_state.auth_api_url = base_url
    st.session_state.current_user = user
    reset_workspace_cache(st.session_state)


def _show_sign_in(base_url: str) -> None:
    st.title("Welcome to TrustDesk", icon=":material/support_agent:")
    st.caption("Sign in to review support operations and assist your customers.")
    sign_in_tab, create_account_tab = st.tabs(["Sign in", "Create account"])

    with sign_in_tab:
        with st.form("sign_in_form"):
            email = st.text_input("Work email", autocomplete="email")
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
                token_response = _client(base_url).login(email.strip(), password)
                _finish_sign_in(base_url, token_response["access_token"])
            except APIError as error:
                st.error(str(error))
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
                _client(base_url).register(
                    new_email.strip(),
                    new_password,
                    full_name.strip(),
                    tenant_name.strip(),
                )
                token_response = _client(base_url).login(
                    new_email.strip(),
                    new_password,
                )
                _finish_sign_in(base_url, token_response["access_token"])
            except APIError as error:
                st.error(str(error))
            else:
                st.rerun()


def _page_runner(
    render_page: Callable[[APIClient], None],
    base_url: str,
) -> Callable[[], None]:
    def run_page() -> None:
        render_page(_client(base_url, st.session_state.access_token))

    return run_page


def run_app() -> None:
    st.set_page_config(
        page_title="TrustDesk support workspace",
        page_icon=":material/support_agent:",
        layout="wide",
        initial_sidebar_state="expanded",
    )
    st.session_state.setdefault(
        "api_base_url",
        os.environ.get("TRUSTDESK_API_URL", "http://127.0.0.1:8000"),
    )
    st.session_state.setdefault("access_token", None)
    st.session_state.setdefault("auth_api_url", None)
    st.session_state.setdefault("current_user", None)

    with st.sidebar:
        st.title("TrustDesk", icon=":material/support_agent:")
        base_url = st.text_input(
            "API base URL",
            key="api_base_url",
            help="The FastAPI server address, for example http://127.0.0.1:8000.",
        ).strip().rstrip("/")
        st.caption("AI support operations")

    parsed_base_url = urlsplit(base_url)
    if parsed_base_url.scheme not in {"http", "https"} or not parsed_base_url.netloc:
        st.error("Enter a valid HTTP or HTTPS API base URL.")
        return

    if (
        st.session_state.access_token
        and base_url != st.session_state.auth_api_url
    ):
        st.session_state.access_token = None
        st.session_state.current_user = None
        reset_workspace_cache(st.session_state)
        st.warning("The API address changed. Sign in to the selected server.")

    if not st.session_state.access_token:
        _show_sign_in(base_url)
        return

    user = st.session_state.current_user or {}
    with st.sidebar:
        st.write(f"Signed in as **{user.get('full_name', 'Support agent')}**")
        st.caption(user.get("tenant_name", ""))
        if st.button("Sign out", icon=":material/logout:"):
            for key in ("access_token", "auth_api_url", "current_user"):
                st.session_state[key] = None
            reset_workspace_cache(st.session_state)
            st.rerun()

    support_pages = []
    ai_pages = []
    for title, url_path, icon, help_text, render_page in _PAGE_DEFINITIONS:
        page = st.Page(
            _page_runner(render_page, base_url),
            title=title,
            url_path=url_path,
            icon=icon,
            help=help_text,
        )
        (ai_pages if url_path in {"knowledge", "triage", "response-drafts", "escalations"} else support_pages).append(page)

    selected_page = st.navigation(
        {"Support": support_pages, "AI tools": ai_pages},
        position="sidebar",
    )
    selected_page.run()
