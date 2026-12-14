from app.frontend_state import initialize_workspace_cache, reset_workspace_cache


def test_initialize_workspace_cache_repairs_missing_or_none_entries() -> None:
    state = {
        "citations_by_ticket": None,
        "drafts_by_ticket": {},
        "triage_checked": None,
    }

    initialize_workspace_cache(state)

    assert state["citations_by_ticket"] == {}
    assert state["drafts_by_ticket"] == {}
    assert state["triage_checked"] == set()


def test_reset_workspace_cache_clears_all_session_ticket_data() -> None:
    state = {
        "citations_by_ticket": {"ticket-1": ["citation"]},
        "drafts_by_ticket": {"ticket-1": "draft"},
        "reviews_by_ticket": {"ticket-1": {"decision": "approved"}},
        "triage_checked": {"ticket-1"},
        "tickets": [{"ticket_id": "ticket-1"}],
        "customers": [{"customer_id": "customer-1"}],
        "selected_ticket_id": "ticket-1",
    }

    reset_workspace_cache(state)

    assert state["citations_by_ticket"] == {}
    assert state["drafts_by_ticket"] == {}
    assert state["reviews_by_ticket"] == {}
    assert state["triage_checked"] == set()
    assert state["tickets"] is None
    assert state["customers"] is None
    assert state["selected_ticket_id"] is None
