from __future__ import annotations

import logging
from time import perf_counter
from typing import Any

import httpx

from .config import ModelProfile, Settings

logger = logging.getLogger(__name__)


class OllamaError(RuntimeError):
    """Raised when the backend cannot talk to the local Ollama runtime cleanly."""


class OllamaClient:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self._client = httpx.AsyncClient(
            base_url=settings.ollama_base_url,
            timeout=httpx.Timeout(
                connect=5.0,
                read=settings.ollama_timeout_seconds,
                write=10.0,
                pool=5.0,
            ),
        )
        self._resolved_cache: dict[str, str] = {}

    async def close(self) -> None:
        await self._client.aclose()

    async def list_models(self) -> list[str]:
        try:
            response = await self._client.get("/api/tags")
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
        cached = self._resolved_cache.get(profile.key)
        if cached:
            return cached

        override = self.settings.get_model_override(profile.key)
        candidates = tuple(candidate for candidate in (override, profile.ollama_model, *profile.aliases) if candidate)
        try:
            available = await self.list_models()
        except OllamaError:
            resolved = override or profile.ollama_model
            self._resolved_cache[profile.key] = resolved
            return resolved

        available_lookup = {name.lower(): name for name in available}
        for candidate in candidates:
            resolved = available_lookup.get(candidate.lower())
            if resolved:
                self._resolved_cache[profile.key] = resolved
                logger.info("Resolved model '%s' -> '%s'", profile.key, resolved)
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
        payload: dict[str, Any] = {
            "model": resolved_model,
            "prompt": prompt,
            "system": system_prompt,
            "stream": False,
            "keep_alive": "5m",
            "options": {
                "temperature": profile.temperature,
                "num_ctx": context_window,
                "num_predict": profile.num_predict,
                "repeat_penalty": profile.repeat_penalty,
            },
        }
        started = perf_counter()
        try:
            response = await self._client.post("/api/generate", json=payload)
            response.raise_for_status()
        except httpx.HTTPError as error:
            raise OllamaError(
                f"Ollama generation failed via {self.settings.ollama_base_url} using model '{resolved_model}'."
            ) from error
        elapsed = perf_counter() - started
        body: dict[str, Any] = response.json()
        answer = str(body.get("response", "")).strip()

        # Prefer Ollama's native timing for accurate TPS
        eval_count = int(body.get("eval_count", 0))
        eval_duration_ns = int(body.get("eval_duration", 0))
        if eval_count > 0 and eval_duration_ns > 0:
            generation_tps = eval_count / (eval_duration_ns / 1e9)
        elif eval_count > 0 and elapsed > 0:
            generation_tps = eval_count / elapsed
        else:
            generation_tps = 0.0

        logger.info(
            "Generation complete: model=%s tokens=%d tps=%.1f wall=%.2fs",
            resolved_model, eval_count, generation_tps, elapsed,
        )
        return answer, generation_tps
