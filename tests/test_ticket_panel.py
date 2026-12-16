from trustdesk_streamlit.pages.tickets import _activity_actor, _activity_summary


def test_created_activity_has_a_system_label_and_readable_summary() -> None:
    activity = {"activity_type": "created", "actor_type": None}

    assert _activity_actor(activity) == "System"
    assert _activity_summary(activity) == "Ticket created"


def test_status_change_summary_includes_old_and_new_status() -> None:
    activity = {
        "activity_type": "status_changed",
        "old_status": "open",
        "new_status": "in_progress",
    }

    assert _activity_summary(activity) == "Status changed from open to in_progress"


def test_ticket_update_summary_names_changed_fields() -> None:
    activity = {
        "activity_type": "ticket_updated",
        "details": {"customer_id": "customer-123", "subject": "Updated subject"},
    }

    assert _activity_summary(activity) == "Ticket updated: Customer Id, Subject"


def test_unknown_activity_type_has_a_fallback_summary() -> None:
    assert _activity_summary({"activity_type": None}) == "Activity recorded"
