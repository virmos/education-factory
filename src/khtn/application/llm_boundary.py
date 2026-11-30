"""Single deterministic transport boundary for every scoring LLM call.

Two call sites used to reach the provider independently: the durable packet
exchange in :mod:`khtn.application.scoring_gateway` and the inline
``provider_infer`` in :mod:`khtn.application.assessment_scoring`. Only the first
pinned ``temperature`` and enforced byte caps, so a caller that omitted the
field silently received stochastic output. This module is the one place that
builds a scoring request, and it accepts no ``temperature`` argument at all.
"""

import json
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

import httpx

from khtn.domain.errors import DomainError, require

REQUEST_LIMIT_BYTES = 64_000
RESPONSE_LIMIT_BYTES = 256_000
UNFINITE = "Non-finite JSON value"
DUPLICATE_KEY = "Duplicate JSON key"


def strict_json(data: str | bytes | bytearray) -> Any:
    def constant(value: str) -> Any:
        raise ValueError(UNFINITE)

    def unique(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError(DUPLICATE_KEY)
            result[key] = value
        return result

    return json.loads(data, parse_constant=constant, object_pairs_hook=unique)


@dataclass(frozen=True)
class ScoringRequest:
    model: str
    operation: str
    messages: list[dict[str, Any]]
    response_format: dict[str, Any] = field(default_factory=lambda: {"type": "json_object"})

    def payload(self) -> dict[str, Any]:
        return {
            "model": self.model,
            "operation": self.operation,
            "temperature": 0.0,
            "messages": self.messages,
            "response_format": self.response_format,
        }

    def wire(self) -> bytes:
        return json.dumps(self.payload(), ensure_ascii=False, allow_nan=False).encode()


@dataclass(frozen=True)
class ScoringReply:
    outcome: str
    body: object
    request_id: str | None
    input_tokens: int | None
    output_tokens: int | None
    status_code: int | None

    @property
    def succeeded(self) -> bool:
        return self.outcome == "SUCCESS"


def bounded_wire(request: ScoringRequest, limit: int | None = REQUEST_LIMIT_BYTES) -> bytes:
    wire = request.wire()
    if limit is not None:
        require(len(wire) <= limit, "PROVIDER_REQUEST_LIMIT",
                "Ngữ cảnh chấm quá lớn.", 422)
    return wire


def _header(request_id: str | None) -> str | None:
    if request_id is not None and len(request_id) > 300:
        return None
    return request_id


def _usage(body: object) -> tuple[int | None, int | None]:
    if not isinstance(body, dict):
        return None, None
    usage = body.get("usage")
    if not isinstance(usage, dict):
        return None, None
    prompt = usage.get("prompt_tokens")
    completion = usage.get("completion_tokens")
    prompt = prompt if type(prompt) is int and prompt >= 0 else None
    completion = completion if type(completion) is int and completion >= 0 else None
    return prompt, completion


def classify_response(status_code: int, body: object, oversized: bool,
                      model: str | None, accept: Callable[[Any], bool] | None = None) -> str:
    if status_code in {429, 500, 502, 503, 504}:
        return "UNAVAILABLE"
    if status_code != 200:
        return "REFUSED"
    if oversized or not isinstance(body, dict):
        return "INVALID_OUTPUT"
    choices = body.get("choices")
    choice = choices[0] if isinstance(choices, list) and len(choices) == 1 else None
    if not isinstance(choice, dict):
        return "INVALID_OUTPUT"
    message = choice.get("message")
    if isinstance(message, dict) and message.get("refusal"):
        return "REFUSED"
    if (not isinstance(message, dict)
            or choice.get("finish_reason") != "stop"
            or not isinstance(message.get("content"), str)
            or message.get("tool_calls") is not None
            or (model is not None and body.get("model") != model)):
        return "INVALID_OUTPUT"
    try:
        content = strict_json(message["content"])
    except (ValueError, TypeError):
        return "INVALID_OUTPUT"
    if accept is None:
        return "SUCCESS" if isinstance(content, dict) else "INVALID_OUTPUT"
    try:
        return "SUCCESS" if accept(content) else "INVALID_OUTPUT"
    except (TypeError, KeyError, ValueError):
        return "INVALID_OUTPUT"


def _parse(raw: bytes, limit: int) -> tuple[object, bool]:
    oversized = len(raw) > limit
    if oversized:
        return None, True
    try:
        return strict_json(raw), False
    except (ValueError, UnicodeError):
        return None, False


def exchange(request: ScoringRequest, settings: Any, *, transport: Any = None,
             stream: bool = False, enforce_model: bool = True,
             request_limit: int | None = REQUEST_LIMIT_BYTES,
             response_limit: int = RESPONSE_LIMIT_BYTES,
             timeout: float | None = None,
             accept: Callable[[Any], bool] | None = None) -> ScoringReply:
    expected_model = request.model if enforce_model else None
    wire = bounded_wire(request, request_limit)
    effective_timeout = (settings.library_provider_timeout_seconds
                         if timeout is None else timeout)
    request_id, body, oversized, status = None, None, False, None
    try:
        with httpx.Client(
            timeout=effective_timeout,
            follow_redirects=False,
            transport=transport,
        ) as client:
            headers = {
                "Authorization": "Bearer " + settings.library_provider_key.get_secret_value(),
                "Content-Type": "application/json",
            }
            if not stream:
                response = client.post(settings.library_provider_url, content=wire, headers=headers)
                status = response.status_code
                request_id = _header(getattr(response, "headers", {}).get("x-request-id"))
                if hasattr(response, "content"):
                    body, oversized = _parse(response.content, response_limit)
                elif hasattr(response, "read"):
                    body, oversized = _parse(response.read(), response_limit)
                else:
                    try:
                        body = response.json()
                    except (ValueError, TypeError):
                        body = None
                    if not isinstance(body, dict):
                        body = None
                input_tokens, output_tokens = _usage(body)
                outcome = classify_response(status, body, oversized, expected_model, accept)
                return ScoringReply(outcome, body, request_id, input_tokens, output_tokens, status)
            with client.stream("POST", settings.library_provider_url, content=wire, headers=headers) as response:
                status = response.status_code
                request_id = _header(getattr(response, "headers", {}).get("x-request-id"))
                data = bytearray()
                for chunk in response.iter_bytes():
                    if len(data) + len(chunk) > response_limit:
                        oversized = True
                        break
                    data.extend(chunk)
                if oversized:
                    body = None
                else:
                    try:
                        body = strict_json(data)
                    except (ValueError, UnicodeError):
                        body = None
    except httpx.TimeoutException:
        return ScoringReply("TIMEOUT", None, request_id, None, None, status)
    except httpx.HTTPError:
        return ScoringReply("UNAVAILABLE", None, request_id, None, None, status)
    input_tokens, output_tokens = _usage(body)
    outcome = classify_response(status, body, oversized, expected_model, accept)
    return ScoringReply(outcome, body, request_id, input_tokens, output_tokens, status)
