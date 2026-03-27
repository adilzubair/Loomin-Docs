from __future__ import annotations

from time import perf_counter
from typing import Any

import httpx

from .config import ModelProfile, Settings


class OllamaError(RuntimeError):
    """Raised when the backend cannot talk to the local Ollama runtime cleanly."""


class OllamaClient:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings

    async def list_models(self) -> list[str]:
        try:
            async with httpx.AsyncClient(timeout=self.settings.ollama_timeout_seconds) as client:
                response = await client.get(f"{self.settings.ollama_base_url}/api/tags")
                response.raise_for_status()
        except httpx.HTTPError as error:
            raise OllamaError(
                f"Unable to reach Ollama at {self.settings.ollama_base_url}. "
                "Start Ollama locally or set OLLAMA_BASE_URL for the active environment."
            ) from error

        body: dict[str, Any] = response.json()
        models = body.get("models", [])
        return [str(model.get("name", "")).strip() for model in models if model.get("name")]

    async def resolve_model_name(self, profile: ModelProfile) -> str:
        override = self.settings.get_model_override(profile.key)
        candidates = tuple(candidate for candidate in (override, profile.ollama_model, *profile.aliases) if candidate)
        try:
            available = await self.list_models()
        except OllamaError:
            if override:
                return override
            return profile.ollama_model

        available_lookup = {name.lower(): name for name in available}
        for candidate in candidates:
            resolved = available_lookup.get(candidate.lower())
            if resolved:
                return resolved

        raise OllamaError(
            "No compatible Ollama model was found for "
            f"'{profile.key}'. Tried: {', '.join(candidates)}. "
            "Create the offline alias from the provided Modelfile or set "
            f"OLLAMA_MODEL_{profile.key.upper()} to a locally available model name."
        )

    async def generate(
        self,
        profile: ModelProfile,
        prompt: str,
        system_prompt: str,
        context_window: int,
    ) -> tuple[str, float]:
        resolved_model = await self.resolve_model_name(profile)
        payload = {
            "model": resolved_model,
            "prompt": prompt,
            "system": system_prompt,
            "stream": False,
            "options": {
                "temperature": profile.temperature,
                "num_ctx": context_window,
            },
        }
        started = perf_counter()
        try:
            async with httpx.AsyncClient(timeout=self.settings.ollama_timeout_seconds) as client:
                response = await client.post(f"{self.settings.ollama_base_url}/api/generate", json=payload)
                response.raise_for_status()
        except httpx.HTTPError as error:
            raise OllamaError(
                f"Ollama generation failed via {self.settings.ollama_base_url} using model '{resolved_model}'."
            ) from error
        elapsed = perf_counter() - started
        body: dict[str, Any] = response.json()
        answer = str(body.get("response", "")).strip()
        eval_count = int(body.get("eval_count", 0))
        generation_tps = eval_count / elapsed if elapsed > 0 else 0.0
        return answer, generation_tps
