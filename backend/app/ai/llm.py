"""OpenAI client wrapper. Failures become LLMUnavailable; nothing here ever pretends to have succeeded."""
import logging

import openai

from app.core.config import get_settings

log = logging.getLogger("medora.ai")


class LLMUnavailable(Exception):
    def __init__(self, reason: str):
        self.reason = reason
        super().__init__(reason)


def ai_status() -> dict:
    s = get_settings()
    if not s.openai_api_key and not s.openai_base_url:
        return {"state": "not_configured", "mode": "none", "model": None}
    if s.openai_base_url:
        offline = "offline-stub" in s.openai_model
        return {"state": "configured", "mode": "offline_stub" if offline else "custom_endpoint", "model": s.openai_model}
    return {"state": "configured", "mode": "openai", "model": s.openai_model}


def complete(messages: list[dict], tools: list[dict]):
    """Run one chat completion and return the assistant message object."""
    s = get_settings()
    if ai_status()["state"] == "not_configured":
        raise LLMUnavailable("not_configured")
    client = openai.OpenAI(api_key=s.openai_api_key or "not-needed", base_url=s.openai_base_url or None,
                           timeout=s.openai_timeout_seconds, max_retries=1)
    extra = {} if s.openai_temperature is None else {"temperature": s.openai_temperature}
    try:
        response = client.chat.completions.create(model=s.openai_model, messages=messages, tools=tools,
                                                  tool_choice="auto", **extra)
    except openai.AuthenticationError as exc:
        log.error("OpenAI rejected the API key")
        raise LLMUnavailable("auth") from exc
    except openai.RateLimitError as exc:
        raise LLMUnavailable("rate_limited") from exc
    except openai.APITimeoutError as exc:
        raise LLMUnavailable("timeout") from exc
    except openai.APIConnectionError as exc:
        raise LLMUnavailable("connection") from exc
    except openai.APIError as exc:
        log.error("OpenAI API error: %s", exc)
        raise LLMUnavailable("api_error") from exc
    if not response.choices:
        raise LLMUnavailable("empty_response")
    return response.choices[0].message
