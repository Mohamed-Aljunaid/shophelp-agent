"""OpenRouter provider (OpenAI-compatible chat completions API) with tool calling.

Lets the same models run without the Gemini free-tier daily quota, e.g. google/gemini-3.5-flash-lite.
"""
import json
import uuid

import httpx

from llm.base import LLMError, LLMResponse, Provider

URL = "https://openrouter.ai/api/v1/chat/completions"
RETRYABLE_CODES = {408, 429, 500, 502, 503, 504}
MAX_TOKENS = 4096  # replies are short; OpenRouter reserves credit for the max, so a cap keeps small balances usable
REPLAY_KEYS = ("role", "content", "tool_calls", "reasoning_details")  # reasoning_details carries Gemini thought signatures


class EmptyReply(Exception):
    """The model returned neither text nor tool calls; usually fine on a retry."""


class OpenRouterError(Exception):
    def __init__(self, code: int, message: str):
        super().__init__(f"{code}: {message}")
        self.code = code


class OpenRouterProvider(Provider):
    name = "openrouter"

    def __init__(self, api_key: str, model: str, client: httpx.Client | None = None, **kwargs):
        super().__init__(model, **kwargs)
        if not api_key:
            raise LLMError("OPENROUTER_API_KEY is not set (see .env.example)")
        self.client = client or httpx.Client(timeout=120)
        self.headers = {"Authorization": f"Bearer {api_key}", "X-Title": "shophelp-agent"}

    def _chat(self, system, messages, tools) -> LLMResponse:
        body = {"model": self.model, "temperature": 0, "max_tokens": MAX_TOKENS, "messages": to_messages(system, messages)}
        if tools:
            body["tools"] = [{"type": "function", "function": t} for t in tools]
        resp = self.client.post(URL, json=body, headers=self.headers)
        data = resp.json() if resp.headers.get("content-type", "").startswith("application/json") else {}
        if resp.status_code != 200 or "error" in data:  # errors can also arrive with status 200
            err = data.get("error") or {}
            raise OpenRouterError(int(err.get("code") or resp.status_code), str(err.get("message") or resp.text[:300]))
        return from_response(data)

    def _is_retryable(self, exc: Exception) -> bool:
        return (isinstance(exc, (EmptyReply, httpx.TransportError))
                or (isinstance(exc, OpenRouterError) and exc.code in RETRYABLE_CODES))


def to_messages(system: str, messages: list[dict]) -> list[dict]:
    """Neutral messages -> OpenAI-style messages."""
    out = [{"role": "system", "content": system}]
    for m in messages:
        if m["role"] == "assistant" and (m.get("provider_data") or {}).get("openrouter_message"):
            raw = m["provider_data"]["openrouter_message"]
            out.append({k: raw[k] for k in REPLAY_KEYS if raw.get(k) is not None})
        elif m["role"] == "assistant":
            msg = {"role": "assistant", "content": m.get("content")}
            if m.get("tool_calls"):
                msg["tool_calls"] = [{"id": c["id"], "type": "function",
                                      "function": {"name": c["name"], "arguments": json.dumps(c["args"])}}
                                     for c in m["tool_calls"]]
            out.append(msg)
        elif m["role"] == "tool":
            out.append({"role": "tool", "tool_call_id": m["tool_call_id"], "content": m["content"]})
        elif m["role"] == "user":
            out.append({"role": "user", "content": m["content"]})
        else:
            raise ValueError(f"unknown role: {m['role']}")
    return out


def from_response(data: dict) -> LLMResponse:
    """Pull text, tool calls and usage out of a chat completion."""
    choices = data.get("choices") or []
    msg = (choices[0].get("message") or {}) if choices else {}
    calls = []
    for c in msg.get("tool_calls") or []:
        c["id"] = c.get("id") or uuid.uuid4().hex[:12]  # ids must match the tool results we send back
        try:
            args = json.loads(c["function"].get("arguments") or "{}")
        except json.JSONDecodeError as exc:
            raise EmptyReply(f"tool call with invalid JSON arguments: {exc}") from exc
        calls.append({"id": c["id"], "name": c["function"]["name"], "args": args})
    text = msg.get("content") or None
    if not text and not calls:
        reason = choices[0].get("finish_reason") if choices else None
        raise EmptyReply(f"OpenRouter returned no content ({reason})")
    usage = data.get("usage") or {}
    return LLMResponse(text=text, tool_calls=calls, provider_data={"openrouter_message": msg},
                       usage={"input_tokens": usage.get("prompt_tokens", 0),
                              "output_tokens": usage.get("completion_tokens", 0)})
