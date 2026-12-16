from __future__ import annotations

import io
import json
import urllib.error
from types import SimpleNamespace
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


def test_ticket_filters_are_encoded_as_api_query_parameters() -> None:
    response = FakeResponse([])
    with patch("app.frontend_api.urllib.request.urlopen", return_value=response) as urlopen:
        APIClient("http://localhost:8000").tickets(
            limit=25,
            offset=50,
            status="in progress",
            channel="email",
        )

    request = urlopen.call_args.args[0]
    assert request.full_url == (
        "http://localhost:8000/api/v1/tickets"
        "?limit=25&offset=50&status=in+progress&channel=email"
    )


def test_upload_document_sends_multipart_body_and_bearer_token() -> None:
    response = FakeResponse({"status": "uploaded"})
    upload = SimpleNamespace(
        name='policy"\r\nX-Injected: yes.txt',
        type="text/plain\r\nX-Injected: yes",
        getvalue=lambda: b"Return policy",
    )
    with patch("app.frontend_api.urllib.request.urlopen", return_value=response) as urlopen:
        result = APIClient("http://localhost:8000", "secret-token").upload_document(
            upload
        )

    request = urlopen.call_args.args[0]
    assert request.full_url == "http://localhost:8000/api/v1/knowledge/documents"
    assert request.get_header("Authorization") == "Bearer secret-token"
    assert request.get_header("Content-type").startswith(
        "multipart/form-data; boundary=TrustDeskBoundary"
    )
    assert b'filename="policyX-Injected: yes.txt"' in request.data
    assert b"X-Injected: yes\r\n" not in request.data
    assert b"Content-Type: application/octet-stream" in request.data
    assert urlopen.call_args.kwargs["timeout"] == 300
    assert b"Return policy" in request.data
    assert result == {"status": "uploaded"}


def test_regular_requests_keep_the_default_timeout() -> None:
    response = FakeResponse({"ok": True})
    with patch("app.frontend_api.urllib.request.urlopen", return_value=response) as urlopen:
        APIClient("http://localhost:8000").get("/health")

    assert urlopen.call_args.kwargs["timeout"] == 30


def test_url_timeout_is_reported_as_api_timeout() -> None:
    with patch(
        "app.frontend_api.urllib.request.urlopen",
        side_effect=urllib.error.URLError(TimeoutError("timed out")),
    ):
        with pytest.raises(APIError, match="API request timed out"):
            APIClient("http://localhost:8000").get("/health")
