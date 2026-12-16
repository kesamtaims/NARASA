"""LLM Adapter. Memakai Claude bila ANTHROPIC_API_KEY tersedia; jika tidak, mengembalikan None."""
import json
import os
import re

from services.settings import MODEL


class LLM:
    def __init__(self, enabled: bool = True):
        self._client = None
        key = os.getenv("ANTHROPIC_API_KEY", "")
        if enabled and key:
            try:
                import anthropic
                self._client = anthropic.Anthropic(api_key=key)
            except Exception:
                self._client = None

    @property
    def available(self) -> bool:
        return self._client is not None

    def complete(self, prompt: str, system: str | None = None, max_tokens: int = 900):
        if not self.available:
            return None
        try:
            kwargs = {"model": MODEL, "max_tokens": max_tokens,
                      "messages": [{"role": "user", "content": prompt}]}
            if system:
                kwargs["system"] = system
            resp = self._client.messages.create(**kwargs)
            return "".join(b.text for b in resp.content if getattr(b, "type", "") == "text").strip()
        except Exception:
            return None

    def complete_json(self, prompt: str, system: str | None = None, max_tokens: int = 1200):
        text = self.complete(prompt, system, max_tokens)
        if not text:
            return None
        text = re.sub(r"^```(?:json)?|```$", "", text.strip(), flags=re.M).strip()
        try:
            return json.loads(text)
        except ValueError:
            return None
