from __future__ import annotations

from time import perf_counter
from typing import Any

import httpx

from .config import ModelProfile, Settings


class OllamaClient:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings

    async def generate(
        self,
        profile: ModelProfile,
        prompt: str,
        system_prompt: str,
        context_window: int,
    ) -> tuple[str, float]:
        payload = {
            "model": profile.ollama_model,
            "prompt": prompt,
            "system": system_prompt,
            "stream": False,
            "options": {
                "temperature": profile.temperature,
                "num_ctx": context_window,
            },
        }
        started = perf_counter()
        async with httpx.AsyncClient(timeout=self.settings.ollama_timeout_seconds) as client:
            response = await client.post(f"{self.settings.ollama_base_url}/api/generate", json=payload)
            response.raise_for_status()
        elapsed = perf_counter() - started
        body: dict[str, Any] = response.json()
        answer = str(body.get("response", "")).strip()
        eval_count = int(body.get("eval_count", 0))
        generation_tps = eval_count / elapsed if elapsed > 0 else 0.0
        return answer, generation_tps
