from __future__ import annotations

import json
import urllib.error
import urllib.request
from typing import Any


class APIError(RuntimeError):
    def __init__(self, message: str, *, status_code: int | None = None):
        super().__init__(message)
        self.status_code = status_code


class APIClient:
    def __init__(self, base_url: str, token: str | None = None):
        self.base_url = base_url.rstrip("/")
        self.token = token

    def request(
        self,
        method: str,
        path: str,
        payload: dict[str, Any] | None = None,
    ) -> Any:
        headers = {"Accept": "application/json"}
        body = None
        if payload is not None:
            headers["Content-Type"] = "application/json"
            body = json.dumps(payload).encode("utf-8")
        if self.token:
            headers["Authorization"] = f"Bearer {self.token}"

        request = urllib.request.Request(
            f"{self.base_url}/{path.lstrip('/')}",
            data=body,
            headers=headers,
            method=method,
        )
        try:
            with urllib.request.urlopen(request, timeout=30) as response:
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

    def get(self, path: str) -> Any:
        return self.request("GET", path)

    def post(self, path: str, payload: dict[str, Any]) -> Any:
        return self.request("POST", path, payload)

    def patch(self, path: str, payload: dict[str, Any]) -> Any:
        return self.request("PATCH", path, payload)
