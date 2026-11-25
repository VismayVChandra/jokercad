import base64
import os
import time

import requests

from . import usage
from .base import ChainTimeUp, LLMProvider, ProviderError, first_answer, model_chain

# A model asked with less time than this would only be cut off, so it isn't asked.
MIN_ATTEMPT_SECONDS = 8.0

_API_URL = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"


def _mime_type(image: bytes) -> str:
    if image.startswith(b"\x89PNG"):
        return "image/png"
    if image[8:12] == b"WEBP":
        return "image/webp"
    return "image/jpeg"


class GeminiProvider(LLMProvider):
    """Calls the Gemini REST API directly; the google-generativeai SDK and its
    dependencies would add ~130 MB to the deploy bundle."""

    name = "gemini"
    supports_images = True

    def __init__(self):
        self.api_key = os.getenv("GEMINI_API_KEY", "")
        # Gemini's free tier limits each model separately (and allows only a few
        # requests a minute), so when one model is busy the next takes over.
        self.models = model_chain(
            os.getenv("GEMINI_MODEL", "gemini-3.6-flash"),
            os.getenv(
                "GEMINI_FALLBACK_MODELS", "gemini-3.8-flash,gemini-3.7-flash,gemini-3.5-flash,gemini-3.1-flash-lite"
            ),
        )
        # Gemini 3 thinks before answering. At its default level a complex part
        # took ~80 s; at "low" ~9 s, with code of similar quality. Empty turns
        # the setting off, for models that don't support a thinking level.
        self.thinking_level = os.getenv("GEMINI_THINKING_LEVEL", "low")
        self.timeout = float(os.getenv("GEMINI_TIMEOUT_SECONDS", "60"))
        # The most time one request spends across all the models above.
        self.chain_seconds = float(os.getenv("GEMINI_CHAIN_SECONDS", "90"))
        # Gemini's context runs to hundreds of thousands of tokens, so a whole
        # generated script fits easily. Capped well below that anyway: the free
        # tier limits requests per minute, and a huge prompt is slow to read.
        self.input_budget = int(os.getenv("GEMINI_INPUT_BUDGET", "60000"))

    def is_configured(self) -> bool:
        return bool(self.api_key)

    def generate(
        self, system_prompt: str, messages: list[dict], review: bool = False, images: list[bytes] | None = None
    ) -> str:
        """images: PNGs shown with the last message."""
        config = {"temperature": 0.2}
        if self.thinking_level:
            config["thinkingConfig"] = {"thinkingLevel": self.thinking_level}
        contents = [
            {"role": "model" if m["role"] == "assistant" else "user", "parts": [{"text": m["content"]}]}
            for m in messages
        ]
        # In order, before the text: the review refers to "the first picture".
        for image in reversed(images or []):
            contents[-1]["parts"].insert(
                0, {"inline_data": {"mime_type": _mime_type(image), "data": base64.b64encode(image).decode("ascii")}}
            )
        body = {
            "system_instruction": {"parts": [{"text": system_prompt}]},
            "contents": contents,
            "generationConfig": config,
        }
        kind = "review" if review else "generate"
        began = time.time()

        def ask(model: str, _is_last: bool) -> str:
            # One request gets a fixed amount of time for the whole chain, not a
            # full timeout per model. A user shouldn't wait several minutes on
            # Gemini when Groq could answer in seconds.
            left = self.chain_seconds - (time.time() - began)
            if left < MIN_ATTEMPT_SECONDS:
                raise ChainTimeUp(f"Gemini timed out: no time left to try {model} (gave {self.chain_seconds:.0f}s)")
            return self._call(model, body, kind, timeout=min(self.timeout, left))

        return first_answer(self.models, ask)

    def _call(self, model: str, body: dict, kind: str = "generate", timeout: float | None = None) -> str:
        started = time.time()

        def failed() -> None:
            # A refused call still counted as a request, so it is recorded, with no tokens.
            usage.record(usage.Call("gemini", model, kind, seconds=time.time() - started, ok=False))

        try:
            resp = requests.post(
                _API_URL.format(model=model),
                json=body,
                headers={"x-goog-api-key": self.api_key},
                timeout=timeout or self.timeout,
            )
        except requests.RequestException as e:
            failed()
            raise ProviderError(f"Gemini request failed ({model}): {e}")

        if resp.status_code != 200:
            failed()
            raise ProviderError(f"Gemini returned {resp.status_code} ({model}): {resp.text[:600]}")

        try:
            data = resp.json()
            parts = data["candidates"][0]["content"]["parts"]
            text = "".join(p.get("text", "") for p in parts)
        except (KeyError, IndexError, ValueError) as e:
            failed()
            raise ProviderError(f"Unexpected Gemini response shape ({model}): {e}")

        # Gemini keeps its reasoning out of the answer but still meters it, so
        # "output" is the answer plus the thinking: what the quota actually loses.
        meta = data.get("usageMetadata") or {}
        thinking = usage.count(meta.get("thoughtsTokenCount"))
        prompt = usage.count(meta.get("promptTokenCount"))
        output = usage.count(meta.get("candidatesTokenCount")) + thinking
        reported = bool(meta) and (prompt or output)
        if not reported:
            prompt = usage.estimate(_request_text(body))
            output = usage.estimate(text)
        usage.record(
            usage.Call("gemini", model, kind, prompt, output, thinking, time.time() - started, estimated=not reported)
        )
        return text


def _request_text(body: dict) -> str:
    """The text the request carried, for estimating when Gemini reports no count."""
    texts = [p.get("text", "") for c in body.get("contents", []) for p in c.get("parts", []) if isinstance(p, dict)]
    system = [p.get("text", "") for p in (body.get("system_instruction") or {}).get("parts", [])]
    return "".join(system + texts)
