from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path


@dataclass
class ModelProfile:
    key: str
    display_name: str
    ollama_model: str
    context_window: int
    completion_reserve: int
    temperature: float = 0.2


@dataclass
class Settings:
    root_dir: Path = field(default_factory=lambda: Path(__file__).resolve().parents[2])
    data_dir: Path = field(default_factory=lambda: Path(__file__).resolve().parents[1] / "data")
    upload_dir: Path = field(default_factory=lambda: Path(__file__).resolve().parents[1] / "data" / "uploads")
    database_path: Path = field(default_factory=lambda: Path(__file__).resolve().parents[1] / "data" / "loomin_docs.db")
    ollama_base_url: str = "http://ollama:11434"
    ollama_timeout_seconds: float = 120.0
    chunk_size: int = 800
    chunk_overlap: int = 120
    retrieval_limit: int = 5
    embedding_dimensions: int = 384
    model_profiles: tuple[ModelProfile, ...] = (
        ModelProfile(
            key="llama3",
            display_name="Llama 3 8B Instruct",
            ollama_model="loomin-llama3",
            context_window=8192,
            completion_reserve=1024,
        ),
        ModelProfile(
            key="mistral",
            display_name="Mistral 7B Instruct",
            ollama_model="loomin-mistral",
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


settings = Settings()
