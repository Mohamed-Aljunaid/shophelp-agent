"""OpenRouter provider: message conversion, replay of reasoning details, errors and retries (no network)."""
import json

import httpx
import pytest

from config import Settings
from llm import LLMError, get_provider
from llm.openrouter import EmptyReply, OpenRouterProvider, from_response, to_messages


def reply(message: dict, usage=None, finish="stop") -> dict:
    return {"choices": [{"message": message, "finish_reason": finish}],
            "usage": usage or {"prompt_tokens": 100, "completion_tokens": 20}}


def provider(handler, **kwargs) -> OpenRouterProvider:
    client = httpx.Client(transport=httpx.MockTransport(handler))
    return OpenRouterProvider("key", "google/gemini-3.5-flash-lite", client=client, max_rpm=0, **kwargs)


def test_to_messages_maps_roles():
    out = to_messages("SYS", [
        {"role": "user", "content": "hi"},
        {"role": "assistant", "content": None, "tool_calls": [{"id": "c1", "name": "calculate", "args": {"expression": "1+1"}}]},
        {"role": "tool", "tool_call_id": "c1", "name": "calculate", "content": "2.0"},
    ])
    assert out[0] == {"role": "system", "content": "SYS"}
    assert out[2]["tool_calls"][0]["function"] == {"name": "calculate", "arguments": '{"expression": "1+1"}'}
    assert out[3] == {"role": "tool", "tool_call_id": "c1", "content": "2.0"}


def test_reasoning_details_are_replayed():
    raw = {"role": "assistant", "content": None, "reasoning_details": [{"type": "reasoning.encrypted", "data": "sig"}],
           "tool_calls": [{"id": "c1", "type": "function", "function": {"name": "calculate", "arguments": "{}"}}],
           "refusal": None}
    resp = from_response(reply(raw))
    out = to_messages("S", [resp.to_message()])
    assert out[1]["reasoning_details"] == [{"type": "reasoning.encrypted", "data": "sig"}]
    assert "refusal" not in out[1]


def test_from_response_reads_calls_text_and_usage():
    resp = from_response(reply({"role": "assistant", "content": "ok", "tool_calls": [
        {"function": {"name": "get_user_details", "arguments": '{"user_id": "u1"}'}}]}))
    assert resp.text == "ok"
    assert resp.tool_calls[0]["name"] == "get_user_details" and resp.tool_calls[0]["args"] == {"user_id": "u1"}
    assert resp.tool_calls[0]["id"]  # filled in when missing
    assert resp.usage == {"input_tokens": 100, "output_tokens": 20}


def test_empty_reply_is_retried(monkeypatch):
    monkeypatch.setattr("time.sleep", lambda s: None)
    answers = [reply({"role": "assistant", "content": ""}), reply({"role": "assistant", "content": "hello"})]
    p = provider(lambda req: httpx.Response(200, json=answers.pop(0)))
    assert p.chat("S", [{"role": "user", "content": "hi"}]).text == "hello"


def test_request_body_and_rate_limit_retry(monkeypatch):
    monkeypatch.setattr("time.sleep", lambda s: None)
    seen = []

    def handler(req):
        seen.append(json.loads(req.content))
        if len(seen) == 1:
            return httpx.Response(429, json={"error": {"code": 429, "message": "slow down"}})
        return httpx.Response(200, json=reply({"role": "assistant", "content": "hi"}))

    tools = [{"name": "calculate", "description": "math", "parameters": {"type": "object", "properties": {}}}]
    assert provider(handler).chat("S", [{"role": "user", "content": "x"}], tools).text == "hi"
    assert seen[1]["temperature"] == 0 and seen[1]["max_tokens"] == 4096 and seen[1]["tools"][0] == {"type": "function", "function": tools[0]}


def test_error_in_200_body_and_permanent_error(monkeypatch):
    monkeypatch.setattr("time.sleep", lambda s: None)
    p = provider(lambda req: httpx.Response(200, json={"error": {"code": 401, "message": "bad key"}}))
    with pytest.raises(LLMError, match="401: bad key"):
        p.chat("S", [{"role": "user", "content": "x"}])


def test_invalid_json_arguments_count_as_empty():
    with pytest.raises(EmptyReply):
        from_response(reply({"role": "assistant", "tool_calls": [{"id": "c", "function": {"name": "x", "arguments": "{bad"}}]}))


def test_factory_needs_key():
    with pytest.raises(LLMError, match="OPENROUTER_API_KEY"):
        get_provider(Settings(_env_file=None, llm_provider="openrouter"))
    p = get_provider(Settings(_env_file=None, llm_provider="openrouter", openrouter_api_key="k", llm_cache=False))
    assert p.name == "openrouter" and p.model == "google/gemini-3.5-flash-lite"
