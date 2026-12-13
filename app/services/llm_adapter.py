import json
import urllib.error
import urllib.request
from abc import ABC, abstractmethod

from app.core.config import settings


class LLMAdapterError(RuntimeError):
    def __init__(self, message: str, *, code: str = "provider_error"):
        super().__init__(message)
        self.code = code


class LLMAdapter(ABC):
    @abstractmethod
    def generate_structured(
        self,
        system_prompt: str,
        user_prompt: str,
    ) -> str:
        raise NotImplementedError


class OpenAICompatibleAdapter(LLMAdapter):
    def generate_structured(
        self,
        system_prompt: str,
        user_prompt: str,
    ) -> str:
        if not settings.LLM_API_KEY:
            raise LLMAdapterError("LLM_API_KEY is not configured")

        url = settings.LLM_BASE_URL.rstrip("/") + "/chat/completions"
        payload = {
            "model": settings.LLM_MODEL_NAME,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            "temperature": 0,
            "response_format": {"type": "json_object"},
        }
        headers = {
            "Authorization": f"Bearer {settings.LLM_API_KEY}",
            "Content-Type": "application/json",
        }
        if settings.LLM_HTTP_REFERER:
            headers["HTTP-Referer"] = settings.LLM_HTTP_REFERER
        if settings.LLM_APP_TITLE:
            headers["X-Title"] = settings.LLM_APP_TITLE

        request = urllib.request.Request(
            url,
            data=json.dumps(payload).encode("utf-8"),
            headers=headers,
            method="POST",
        )

        try:
            with urllib.request.urlopen(
                request,
                timeout=settings.LLM_TIMEOUT_SECONDS,
            ) as response:
                response_payload = json.loads(response.read().decode("utf-8"))
        except urllib.error.HTTPError as error:
            if error.code == 402:
                raise LLMAdapterError(
                    "provider payment required",
                    code="provider_payment_required",
                ) from error
            if error.code == 401:
                raise LLMAdapterError(
                    "provider authentication failed",
                    code="provider_authentication_failed",
                ) from error
            if error.code in {408, 429, 500, 502, 503, 504}:
                raise LLMAdapterError(
                    "provider transient failure",
                    code="provider_transient_failure",
                ) from error
            raise LLMAdapterError(
                "provider request failed",
                code="provider_request_failed",
            ) from error
        except (urllib.error.URLError, TimeoutError) as error:
            raise LLMAdapterError("provider unavailable") from error
        except json.JSONDecodeError as error:
            raise LLMAdapterError("provider returned invalid JSON") from error

        try:
            return response_payload["choices"][0]["message"]["content"]
        except (KeyError, IndexError, TypeError) as error:
            raise LLMAdapterError("provider response missing message") from error
