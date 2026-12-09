"""Pluggable answer generation. Providers: anthropic, ollama, or none (retrieval-only)."""
import httpx

import config

SYSTEM_PROMPT = (
    "You answer questions strictly using the numbered context passages provided. "
    "Cite the passages you use inline like [1] or [2][3]. "
    "If the context does not contain the answer, say you could not find it in the uploaded "
    "documents instead of guessing. Be concise and accurate. "
    "Reply in the same language the user wrote the question in."
)


def build_context(hits: list[dict]) -> str:
    return "\n\n".join(
        f"[{i}] ({h['filename']}, page {h['page']})\n{h['text']}" for i, h in enumerate(hits, start=1)
    )


def _user_prompt(question: str, hits: list[dict]) -> str:
    return f"Context passages:\n\n{build_context(hits)}\n\nQuestion: {question}"


def _history_messages(history: list[dict]) -> list[dict]:
    """Keep the last few turns so follow-up questions work."""
    out = []
    for m in history[-6:]:
        if m.get("role") in ("user", "assistant") and m.get("content"):
            out.append({"role": m["role"], "content": m["content"]})
    return out


def _anthropic(question: str, hits: list[dict], history: list[dict]) -> str:
    import anthropic

    client = anthropic.Anthropic(api_key=config.ANTHROPIC_API_KEY)
    messages = _history_messages(history) + [{"role": "user", "content": _user_prompt(question, hits)}]
    resp = client.messages.create(
        model=config.ANTHROPIC_MODEL,
        max_tokens=1024,
        system=SYSTEM_PROMPT,
        messages=messages,
    )
    return "".join(block.text for block in resp.content if block.type == "text")


def _ollama(question: str, hits: list[dict], history: list[dict]) -> str:
    messages = (
        [{"role": "system", "content": SYSTEM_PROMPT}]
        + _history_messages(history)
        + [{"role": "user", "content": _user_prompt(question, hits)}]
    )
    r = httpx.post(
        f"{config.OLLAMA_URL}/api/chat",
        json={"model": config.OLLAMA_MODEL, "messages": messages, "stream": False},
        timeout=180,
    )
    r.raise_for_status()
    return r.json()["message"]["content"]


def _extractive(question: str, hits: list[dict]) -> str:
    """No LLM configured: show the best matching passages so the app still works end to end."""
    lines = ["No LLM is configured (LLM_PROVIDER=none), so here are the most relevant passages:\n"]
    for i, h in enumerate(hits[:3], start=1):
        snippet = h["text"][:400].strip()
        lines.append(f"[{i}] {snippet}…")
    return "\n\n".join(lines)


def generate_answer(question: str, hits: list[dict], history: list[dict]) -> str:
    if not hits:
        return "I could not find anything relevant in the uploaded documents."

    provider = config.LLM_PROVIDER
    if provider == "anthropic":
        if not config.ANTHROPIC_API_KEY:
            raise RuntimeError("LLM_PROVIDER=anthropic but ANTHROPIC_API_KEY is not set.")
        return _anthropic(question, hits, history)
    if provider == "ollama":
        return _ollama(question, hits, history)
    return _extractive(question, hits)
