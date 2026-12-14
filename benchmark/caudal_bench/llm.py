"""Claude calls for the LLM layer, with a disk cache and a cost counter.

Two jobs:
- extraction (Claude Haiku 5.5): which entities a chat turn refers to;
- answering (Claude Sonnet 5.5): answer a probe from the context a method picked.

Every response is cached on disk by a hash of the request, so a rerun costs nothing.
"""

from __future__ import annotations

import hashlib
import json
import os
import threading
from dataclasses import dataclass, field
from pathlib import Path

EXTRACT_MODEL = "claude-haiku-5-5"
ANSWER_MODEL = "claude-sonnet-5-5"

# US dollars per million tokens, from the Claude API price list (2026-11).
PRICES = {
    "claude-haiku-5-5": (0.10, 0.50),
    "claude-sonnet-5-5": (2.00, 10.00),
}


@dataclass
class Usage:
    calls: int = 0
    cached: int = 0
    input_tokens: int = 0
    output_tokens: int = 0
    by_model: dict[str, list[int]] = field(default_factory=dict)
    _lock: threading.Lock = field(default_factory=threading.Lock, repr=False)

    def add(self, model: str, input_tokens: int, output_tokens: int) -> None:
        with self._lock:
            self.calls += 1
            self.input_tokens += input_tokens
            self.output_tokens += output_tokens
            m = self.by_model.setdefault(model, [0, 0])
            m[0] += input_tokens
            m[1] += output_tokens

    def hit(self) -> None:
        with self._lock:
            self.cached += 1

    def dollars(self) -> float:
        total = 0.0
        for model, (i, o) in self.by_model.items():
            pin, pout = PRICES[model]
            total += i / 1e6 * pin + o / 1e6 * pout
        return total

    def line(self) -> str:
        return (f"{self.calls} API calls ({self.cached} from cache), {self.input_tokens:,} input and "
                f"{self.output_tokens:,} output tokens, about ${self.dollars():.2f}")


class Claude:
    """A thin wrapper around the Anthropic client: caching, usage and refusal checks."""

    def __init__(self, cache_dir: Path, client=None):
        self.cache_dir = cache_dir
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self.usage = Usage()
        self._client = client

    @property
    def client(self):
        if self._client is None:
            import anthropic

            self._client = anthropic.Anthropic()
        return self._client

    def _cached(self, request: dict, call) -> dict:
        key = hashlib.sha256(json.dumps(request, sort_keys=True).encode()).hexdigest()
        path = self.cache_dir / f"{key}.json"
        try:
            result = json.loads(path.read_text())
            self.usage.hit()
            return result
        except (FileNotFoundError, json.JSONDecodeError):
            pass  # not cached yet, or another thread is writing it
        result = call()
        # Write to a temporary file and rename it, so no thread reads a half-written file.
        tmp = path.with_suffix(f".{threading.get_ident()}.tmp")
        tmp.write_text(json.dumps(result))
        os.replace(tmp, path)
        return result

    def extract(self, system: str, prompt: str, schema: dict) -> dict:
        """Return the JSON object Claude Haiku 5.5 writes for `schema`."""
        request = {
            "model": EXTRACT_MODEL,
            "max_tokens": 2000,
            "system": system,
            "messages": [{"role": "user", "content": prompt}],
            "output_config": {"effort": "low", "format": {"type": "json_schema", "schema": schema}},
        }

        def call():
            r = self.client.messages.create(**request)
            self.usage.add(EXTRACT_MODEL, r.usage.input_tokens, r.usage.output_tokens)
            if r.stop_reason == "refusal":
                return {"refused": True}
            if r.stop_reason == "max_tokens":
                raise RuntimeError("extraction hit max_tokens")
            text = next(b.text for b in r.content if b.type == "text")
            return json.loads(text)

        return self._cached(request, call)

    def answer(self, system: str, prompt: str, schema: dict) -> dict:
        """Return {"json": {...}, "refused": bool} from Claude Sonnet 5.5."""
        request = {
            "model": ANSWER_MODEL,
            "max_tokens": 4000,
            "system": system,
            "messages": [{"role": "user", "content": prompt}],
            "output_config": {"effort": "low", "format": {"type": "json_schema", "schema": schema}},
        }

        def call():
            # Server-side fallback: if Sonnet declines for policy reasons, the API
            # retries on its default fallback model inside the same call.
            r = self.client.beta.messages.create(
                **request, betas=["server-side-fallback-2026-07-01"], fallbacks="default"
            )
            self.usage.add(ANSWER_MODEL, r.usage.input_tokens, r.usage.output_tokens)
            if r.stop_reason == "refusal":
                return {"json": {"item": "", "answer": ""}, "refused": True}
            text = "".join(b.text for b in r.content if b.type == "text")
            return {"json": json.loads(text), "refused": False}

        return self._cached(request, call)


def estimate_dollars(calls: list[tuple[str, int, int]]) -> float:
    """calls: (model, input tokens, output tokens) estimates."""
    total = 0.0
    for model, i, o in calls:
        pin, pout = PRICES[model]
        total += i / 1e6 * pin + o / 1e6 * pout
    return total
