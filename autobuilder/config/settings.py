"""Pydantic Settings models for AutoBuilder configuration."""

from __future__ import annotations

from typing import Any, ClassVar, Tuple, Type

from pydantic import BaseModel, Field
from pydantic_settings import BaseSettings, SettingsConfigDict
from pydantic_settings.main import PydanticBaseSettingsSource


class LLMConfig(BaseModel):
    # Provider options: anthropic | ollama | groq | openai | openai_compat
    provider: str = "anthropic"
    # Anthropic defaults:  claude-sonnet-4-6 / claude-haiku-4-5-20251001
    # Ollama defaults:      llama3.2 / llama3.2          (free, local)
    # Groq defaults:        llama-3.3-70b-versatile / llama-3.1-8b-instant  (free tier)
    # OpenAI defaults:      gpt-4o / gpt-4o-mini
    model: str = "claude-sonnet-4-6"
    fast_model: str = "claude-haiku-4-5-20251001"
    temperature: float = 0.3
    max_tokens: int = 8192
    # For openai_compat provider: set OPENAI_API_BASE env var to your endpoint


class BudgetConfig(BaseModel):
    max_branches: int = 5
    max_iterations_per_branch: int = 8
    max_total_llm_calls: int = 80
    max_wall_time_seconds: int = 1800
    min_score_to_proceed: float = 0.30


class ResearchConfig(BaseModel):
    max_search_queries: int = 6
    search_provider: str = "duckduckgo"


class EvaluationConfig(BaseModel):
    run_tests: bool = True
    run_linting: bool = True
    test_timeout_seconds: int = 60
    weights: dict[str, float] = Field(
        default_factory=lambda: {
            "functional": 0.40,
            "alignment": 0.30,
            "quality": 0.20,
            "performance": 0.10,
        }
    )


class StorageConfig(BaseModel):
    workspace_dir: str = "./workspace"


class TracingConfig(BaseModel):
    enabled: bool = False
    project: str = "autobuilder"


class Settings(BaseSettings):
    llm: LLMConfig = Field(default_factory=LLMConfig)
    budget: BudgetConfig = Field(default_factory=BudgetConfig)
    research: ResearchConfig = Field(default_factory=ResearchConfig)
    evaluation: EvaluationConfig = Field(default_factory=EvaluationConfig)
    storage: StorageConfig = Field(default_factory=StorageConfig)
    tracing: TracingConfig = Field(default_factory=TracingConfig)

    model_config = SettingsConfigDict(
        env_file=".env",
        env_nested_delimiter="__",
        toml_file="autobuilder.toml",
        extra="ignore",
    )

    @classmethod
    def settings_customise_sources(
        cls,
        settings_cls: Type[BaseSettings],
        init_settings: PydanticBaseSettingsSource,
        env_settings: PydanticBaseSettingsSource,
        dotenv_settings: PydanticBaseSettingsSource,
        file_secret_settings: PydanticBaseSettingsSource,
    ) -> Tuple[PydanticBaseSettingsSource, ...]:
        from pydantic_settings import TomlConfigSettingsSource
        return (
            init_settings,
            env_settings,
            dotenv_settings,
            TomlConfigSettingsSource(settings_cls),
            file_secret_settings,
        )

    @property
    def db_path(self) -> str:
        return f"{self.storage.workspace_dir}/db/autobuilder.db"

    @property
    def checkpoint_db_path(self) -> str:
        return f"{self.storage.workspace_dir}/db/checkpoints.db"

    @property
    def runs_dir(self) -> str:
        return f"{self.storage.workspace_dir}/runs"
