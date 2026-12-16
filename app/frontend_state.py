from __future__ import annotations

from collections.abc import MutableMapping
from typing import Any


_CACHE_KEYS = (
    "orders_by_customer",
    "ticket_context_by_id",
    "triage_by_ticket",
    "citations_by_ticket",
    "drafts_by_ticket",
    "reviews_by_ticket",
)


def initialize_workspace_cache(state: MutableMapping[str, Any]) -> None:
    for key in _CACHE_KEYS:
        if not isinstance(state.get(key), dict):
            state[key] = {}
    if not isinstance(state.get("triage_checked"), set):
        state["triage_checked"] = set()


def reset_workspace_cache(state: MutableMapping[str, Any]) -> None:
    for key in _CACHE_KEYS:
        state[key] = {}
    state["triage_checked"] = set()
    state["tickets"] = None
    state["customers"] = None
    state["selected_ticket_id"] = None
