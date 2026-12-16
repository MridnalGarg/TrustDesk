from __future__ import annotations

import json
import os
import re
import urllib.error
import urllib.request
from typing import Any
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit
from uuid import uuid4


DEFAULT_REQUEST_TIMEOUT_SECONDS = 30
KNOWLEDGE_UPLOAD_TIMEOUT_SECONDS = 300


class APIError(RuntimeError):
    def __init__(self, message: str, *, status_code: int | None = None):
        super().__init__(message)
        self.message = message
        self.status_code = status_code


class APIClient:
    def __init__(
        self,
        base_url: str | None = None,
        token: str | None = None,
    ):
        base_url = base_url or os.environ.get(
            "TRUSTDESK_API_URL",
            "http://127.0.0.1:8000",
        )
        self.base_url = base_url.rstrip("/")
        self.token = token

    def request(
        self,
        method: str,
        path: str,
        payload: dict[str, Any] | None = None,
        *,
        body: bytes | None = None,
        content_type: str | None = None,
        timeout: float = DEFAULT_REQUEST_TIMEOUT_SECONDS,
    ) -> Any:
        headers = {"Accept": "application/json"}
        if payload is not None:
            headers["Content-Type"] = "application/json"
            body = json.dumps(payload).encode("utf-8")
        elif content_type is not None:
            headers["Content-Type"] = content_type
        if self.token:
            headers["Authorization"] = f"Bearer {self.token}"

        request = urllib.request.Request(
            self._url(path),
            data=body,
            headers=headers,
            method=method,
        )
        try:
            with urllib.request.urlopen(request, timeout=timeout) as response:
                response_body = response.read()
        except urllib.error.HTTPError as error:
            response_body = error.read()
            try:
                error_payload = json.loads(response_body.decode("utf-8"))
            except (UnicodeDecodeError, json.JSONDecodeError):
                detail = response_body.decode("utf-8", errors="replace").strip()
            else:
                detail = (
                    error_payload.get("detail", error_payload)
                    if isinstance(error_payload, dict)
                    else error_payload
                )
                if not isinstance(detail, str):
                    detail = json.dumps(detail, ensure_ascii=False)
            raise APIError(
                detail or str(error),
                status_code=error.code,
            ) from error
        except urllib.error.URLError as error:
            if isinstance(error.reason, TimeoutError):
                raise APIError("The API request timed out") from error
            raise APIError(f"Could not connect to the API: {error.reason}") from error
        except ConnectionError as error:
            raise APIError("The connection to the API was interrupted") from error
        except TimeoutError as error:
            raise APIError("The API request timed out") from error

        if not response_body:
            return None
        try:
            return json.loads(response_body.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as error:
            raise APIError("The API returned an invalid JSON response") from error

    def _url(
        self,
        path: str,
        params: dict[str, Any] | None = None,
    ) -> str:
        parsed_path = urlsplit(path)
        url = (
            parsed_path
            if parsed_path.scheme and parsed_path.netloc
            else urlsplit(f"{self.base_url}/{path.lstrip('/')}")
        )
        if not params:
            return urlunsplit(url)
        query_params = dict(parse_qsl(url.query, keep_blank_values=True))
        query_params.update(params)
        query = urlencode(query_params, doseq=True)
        return urlunsplit((url.scheme, url.netloc, url.path, query, url.fragment))

    def get(
        self,
        path: str,
        params: dict[str, Any] | None = None,
    ) -> Any:
        return self.request("GET", self._url(path, params))

    def post(
        self,
        path: str,
        payload: dict[str, Any] | None = None,
    ) -> Any:
        return self.request("POST", path, payload)

    def patch(self, path: str, payload: dict[str, Any]) -> Any:
        return self.request("PATCH", path, payload)

    def login(self, email: str, password: str) -> Any:
        return self.post(
            "/api/v1/auth/token",
            {"email": email, "password": password},
        )

    def register(
        self,
        email: str,
        password: str,
        full_name: str,
        tenant_name: str,
    ) -> Any:
        return self.post(
            "/api/v1/auth/register",
            {
                "email": email,
                "password": password,
                "full_name": full_name,
                "tenant_name": tenant_name,
            },
        )

    def me(self) -> Any:
        return self.get("/api/v1/auth/me")

    def health(self) -> Any:
        return self.get("/health")

    def customers(self, limit: int = 50, offset: int = 0) -> Any:
        return self.get(
            "/api/v1/customers",
            {"limit": limit, "offset": offset},
        )

    def customer(self, customer_id: str) -> Any:
        return self.get(f"/api/v1/customers/{customer_id}")

    def create_customer(self, payload: dict[str, Any]) -> Any:
        return self.post("/api/v1/customers", payload)

    def update_customer(
        self,
        customer_id: str,
        payload: dict[str, Any],
    ) -> Any:
        return self.patch(f"/api/v1/customers/{customer_id}", payload)

    def orders(
        self,
        limit: int = 50,
        offset: int = 0,
        status: str | None = None,
        customer_id: str | None = None,
    ) -> Any:
        params: dict[str, Any] = {"limit": limit, "offset": offset}
        if status:
            params["status"] = status
        if customer_id:
            params["customer_id"] = customer_id
        return self.get("/api/v1/orders", params)

    def order(self, order_id: str) -> Any:
        return self.get(f"/api/v1/orders/{order_id}")

    def create_order(self, payload: dict[str, Any]) -> Any:
        return self.post("/api/v1/orders", payload)

    def tickets(
        self,
        limit: int = 50,
        offset: int = 0,
        status: str | None = None,
        customer_id: str | None = None,
        order_id: str | None = None,
        channel: str | None = None,
    ) -> Any:
        params: dict[str, Any] = {"limit": limit, "offset": offset}
        for key, value in {
            "status": status,
            "customer_id": customer_id,
            "order_id": order_id,
            "channel": channel,
        }.items():
            if value:
                params[key] = value
        return self.get("/api/v1/tickets", params)

    def ticket(self, ticket_id: str) -> Any:
        return self.get(f"/api/v1/tickets/{ticket_id}")

    def create_ticket(self, payload: dict[str, Any]) -> Any:
        return self.post("/api/v1/tickets", payload)

    def update_ticket(self, ticket_id: str, payload: dict[str, Any]) -> Any:
        return self.patch(f"/api/v1/tickets/{ticket_id}", payload)

    def ticket_history(self, ticket_id: str) -> Any:
        return self.get(f"/api/v1/tickets/{ticket_id}/history")

    def add_message(self, ticket_id: str, content: str) -> Any:
        return self.post(
            f"/api/v1/tickets/{ticket_id}/messages",
            {
                "sender_type": "agent",
                "sender_id": None,
                "content": content,
            },
        )

    def run_triage(self, ticket_id: str) -> Any:
        return self.post(f"/api/v1/tickets/{ticket_id}/triage", {})

    def get_triage(self, ticket_id: str) -> Any:
        return self.get(f"/api/v1/tickets/{ticket_id}/triage")

    def generate_draft(
        self,
        ticket_id: str,
        payload: dict[str, Any],
    ) -> Any:
        return self.post(f"/api/v1/tickets/{ticket_id}/draft", payload)

    def ticket_drafts(
        self,
        ticket_id: str,
        status: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> Any:
        params: dict[str, Any] = {"limit": limit, "offset": offset}
        if status:
            params["status"] = status
        return self.get(f"/api/v1/tickets/{ticket_id}/drafts", params)

    def draft(self, draft_id: str) -> Any:
        return self.get(f"/api/v1/drafts/{draft_id}")

    def approve_draft(
        self,
        draft_id: str,
        edited_text: str | None = None,
    ) -> Any:
        payload = {}
        if edited_text is not None:
            payload["edited_draft_text"] = edited_text
        return self.post(f"/api/v1/drafts/{draft_id}/approve", payload)

    def reject_draft(
        self,
        draft_id: str,
        reason: str,
        regenerate: bool = False,
    ) -> Any:
        return self.post(
            f"/api/v1/drafts/{draft_id}/reject",
            {
                "reason": reason,
                "request_regeneration": regenerate,
            },
        )

    def upload_document(self, uploaded_file: Any) -> Any:
        boundary = f"TrustDeskBoundary{uuid4().hex}"
        filename = (
            str(uploaded_file.name)
            .replace("\r", "")
            .replace("\n", "")
            .replace('"', "")
            .replace("\\", "_")
        )
        media_type = str(uploaded_file.type or "application/octet-stream")
        if not re.fullmatch(
            r"[A-Za-z0-9!#$&^_.+-]+/[A-Za-z0-9!#$&^_.+-]+",
            media_type,
        ):
            media_type = "application/octet-stream"
        content = uploaded_file.getvalue()
        body = (
            f"--{boundary}\r\n"
            f'Content-Disposition: form-data; name="file"; filename="{filename}"\r\n'
            f"Content-Type: {media_type}\r\n\r\n"
        ).encode("utf-8") + content + f"\r\n--{boundary}--\r\n".encode("ascii")
        return self.request(
            "POST",
            "/api/v1/knowledge/documents",
            body=body,
            content_type=f"multipart/form-data; boundary={boundary}",
            timeout=KNOWLEDGE_UPLOAD_TIMEOUT_SECONDS,
        )

    def search_knowledge(self, query: str, limit: int = 5) -> Any:
        return self.post(
            "/api/v1/knowledge/search",
            {"query": query, "limit": limit},
        )
