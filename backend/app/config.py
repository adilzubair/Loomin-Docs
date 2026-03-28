from __future__ import annotations

from dataclasses import dataclass, field
import os
from pathlib import Path
from typing import Optional


@dataclass
class ModelProfile:
    key: str
    display_name: str
    ollama_model: str
    context_window: int
    completion_reserve: int
    aliases: tuple[str, ...] = ()
    temperature: float = 0.2
    num_predict: int = 1024
    repeat_penalty: float = 1.1


@dataclass
class Settings:
    root_dir: Path = field(default_factory=lambda: Path(__file__).resolve().parents[2])
    data_dir: Path = field(default_factory=lambda: Path(__file__).resolve().parents[1] / "data")
    upload_dir: Path = field(default_factory=lambda: Path(__file__).resolve().parents[1] / "data" / "uploads")
    database_path: Path = field(default_factory=lambda: Path(__file__).resolve().parents[1] / "data" / "loomin_docs.db")
    offline_models_dir: Path = field(
        default_factory=lambda: Path(os.getenv("OFFLINE_MODELS_DIR", Path(__file__).resolve().parents[2] / "deploy" / "assets" / "models"))
    )
    embedding_model_path: Path = field(
        default_factory=lambda: Path(
            os.getenv(
                "EMBEDDING_MODEL_PATH",
                Path(__file__).resolve().parents[2] / "deploy" / "assets" / "models" / "embeddings" / "all-MiniLM-L6-v2",
            )
        )
    )
    ollama_base_url: str = field(default_factory=lambda: os.getenv("OLLAMA_BASE_URL", "http://127.0.0.1:11434"))
    ollama_timeout_seconds: float = field(default_factory=lambda: float(os.getenv("OLLAMA_TIMEOUT_SECONDS", "120")))
    chunk_size: int = field(default_factory=lambda: int(os.getenv("CHUNK_SIZE", "800")))
    chunk_overlap: int = field(default_factory=lambda: int(os.getenv("CHUNK_OVERLAP", "120")))
    retrieval_limit: int = field(default_factory=lambda: int(os.getenv("RETRIEVAL_LIMIT", "5")))
    embedding_dimensions: int = field(default_factory=lambda: int(os.getenv("EMBEDDING_DIMENSIONS", "384")))
    require_local_embeddings: bool = field(
        default_factory=lambda: os.getenv("REQUIRE_LOCAL_EMBEDDINGS", "false").lower() in {"1", "true", "yes", "on"}
    )
    model_profiles: tuple[ModelProfile, ...] = (
        ModelProfile(
            key="llama3",
            display_name="Llama 3.1 8B Instruct",
            ollama_model="loomin-llama3",
            aliases=("loomin-llama3", "loomin-llama3:latest", "llama3.1:latest", "llama3.1", "llama3"),
            context_window=8192,
            completion_reserve=1024,
        ),
        ModelProfile(
            key="mistral",
            display_name="Mistral 7B Instruct",
            ollama_model="loomin-mistral",
            aliases=("loomin-mistral", "loomin-mistral:latest", "mistral:latest", "mistral", "mistral:7b"),
            context_window=8192,
            completion_reserve=1024,
        ),
    )

    def ensure_directories(self) -> None:
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.upload_dir.mkdir(parents=True, exist_ok=True)

    def get_model(self, key: str) -> ModelProfile:
        for profile in self.model_profiles:
            if profile.key == key:
                return profile
        return self.model_profiles[0]

    def get_model_override(self, key: str) -> Optional[str]:
        return os.getenv(f"OLLAMA_MODEL_{key.upper()}")


settings = Settings()
