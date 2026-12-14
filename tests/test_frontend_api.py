from __future__ import annotations

import io
import json
import urllib.error
from unittest.mock import patch

import pytest

from app.frontend_api import APIClient, APIError


class FakeResponse:
    def __init__(self, body: dict[str, object]):
        self.body = json.dumps(body).encode("utf-8")

    def __enter__(self) -> FakeResponse:
        return self

    def __exit__(self, *args: object) -> None:
        return None

    def read(self) -> bytes:
        return self.body


def test_request_sends_bearer_token_and_json_payload() -> None:
    response = FakeResponse({"ticket_id": "ticket-123"})
    with patch("app.frontend_api.urllib.request.urlopen", return_value=response) as urlopen:
        result = APIClient("http://localhost:8000/", "secret-token").post(
            "/api/v1/tickets",
            {"subject": "Damaged item"},
        )

    request = urlopen.call_args.args[0]
    assert request.full_url == "http://localhost:8000/api/v1/tickets"
    assert request.get_header("Authorization") == "Bearer secret-token"
    assert json.loads(request.data) == {"subject": "Damaged item"}
    assert result == {"ticket_id": "ticket-123"}


def test_http_error_exposes_api_detail_and_status() -> None:
    error_response = urllib.error.HTTPError(
        "http://localhost:8000/api/v1/tickets",
        401,
        "Unauthorized",
        {},
        io.BytesIO(b'{"detail":"Invalid or expired token"}'),
    )
    with patch(
        "app.frontend_api.urllib.request.urlopen",
        side_effect=error_response,
    ):
        with pytest.raises(APIError) as raised:
            APIClient("http://localhost:8000").get("/api/v1/tickets")

    assert raised.value.status_code == 401
    assert str(raised.value) == "Invalid or expired token"


def test_connection_error_is_reported_as_api_error() -> None:
    with patch(
        "app.frontend_api.urllib.request.urlopen",
        side_effect=ConnectionAbortedError("connection reset"),
    ):
        with pytest.raises(APIError, match="connection to the API was interrupted"):
            APIClient("http://localhost:8000").get("/api/v1/tickets")
