import os
import time

import requests

from . import usage
from .base import LLMProvider, ProviderError


class OllamaProvider(LLMProvider):
    name = "ollama"

    def __init__(self):
        self.host = os.getenv("OLLAMA_HOST", "http://localhost:11434")
        self.model = os.getenv("OLLAMA_MODEL", "qwen2.5-coder:7b")
        # Local models are usually served with a modest context window, and
        # overflowing it silently drops the start of the prompt rather than
        # erroring, so this stays conservative.
        self.input_budget = int(os.getenv("OLLAMA_INPUT_BUDGET", "6000"))

    def is_configured(self) -> bool:
        # Always "configured" — availability is checked live in generate().
        return True

    def generate(self, system_prompt: str, messages: list[dict], review: bool = False) -> str:
        started = time.time()
        try:
            resp = requests.post(
                f"{self.host}/api/chat",
                json={
                    "model": self.model,
                    "messages": [{"role": "system", "content": system_prompt}, *messages],
                    "stream": False,
                    "options": {"temperature": 0.2},
                },
                timeout=120,
            )
            resp.raise_for_status()
            data = resp.json()
            text = data["message"]["content"]
            prompt, output = usage.count(data.get("prompt_eval_count")), usage.count(data.get("eval_count"))
            estimated = not (prompt or output)
            if estimated:
                prompt = usage.estimate(system_prompt, *(m["content"] for m in messages))
                output = usage.estimate(text)
            usage.record(
                usage.Call(
                    "ollama", self.model, "review" if review else "generate", prompt, output,
                    seconds=time.time() - started, estimated=estimated,
                )
            )
            return text
        except Exception as e:
            usage.record(
                usage.Call("ollama", self.model, "review" if review else "generate", seconds=time.time() - started, ok=False)
            )
            raise ProviderError(f"Ollama call failed (is `ollama serve` running? is the model pulled?): {e}")
