"""Synchronous OpenAI-compatible chat transport."""
import os

import httpx


class LLMUnavailable(RuntimeError):
    """The model endpoint could not serve the request."""


def chat(messages: list[dict], *, json_schema: dict | None = None, timeout: float | None = None,
         thinking: bool = True, max_tokens: int | None = None) -> str:
    base = os.getenv("TREEGRAPH_LLM_BASE", "https://promus.kulimi.tw/v1").rstrip("/")
    body = dict(model=os.getenv("TREEGRAPH_LLM_MODEL", "qwen3.8-flash-next-zh-hant"),
                messages=messages, stream=False, seed=42)
    timeout = timeout or float(os.getenv("TREEGRAPH_LLM_TIMEOUT", "120"))
    if not thinking:
        # vLLM/Qwen reads chat_template_kwargs; Ollama ignores it and needs reasoning_effort="none".
        if os.getenv("TREEGRAPH_LLM_NO_THINK", "template") == "reasoning_effort":
            body["reasoning_effort"] = "none"
        else:
            body["chat_template_kwargs"] = {"enable_thinking": False}
    if max_tokens:
        body["max_tokens"] = max_tokens
    if json_schema is not None:
        body["response_format"] = {"type": "json_schema", "json_schema": {"name": "out", "schema": json_schema}}
    try:
        response = httpx.post(f"{base}/chat/completions", json=body, timeout=timeout,
                              headers={"Authorization": "Bearer " + os.environ["PROMUS_API_KEY"]})
    except (httpx.ConnectError, httpx.TimeoutException) as exc:
        raise LLMUnavailable(str(exc)) from exc
    if response.is_server_error:
        raise LLMUnavailable(f"LLM returned HTTP {response.status_code}")
    response.raise_for_status()
    return response.json()["choices"][0]["message"]["content"]
