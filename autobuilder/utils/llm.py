"""LLM factory — returns the right LangChain LLM based on configured provider.

Supported providers:
  anthropic   — Claude models (requires ANTHROPIC_API_KEY)
  ollama      — Local open-source models via Ollama (free, no API key)
  groq        — Groq cloud API (free tier, requires GROQ_API_KEY)
  openai      — OpenAI GPT models (requires OPENAI_API_KEY)
  openai_compat — Any OpenAI-compatible endpoint (e.g. LM Studio, vLLM, Together.ai)
"""

from __future__ import annotations

from functools import lru_cache
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from langchain_core.language_models import BaseChatModel


def get_llm(
    provider: str | None = None,
    model: str | None = None,
    temperature: float | None = None,
    max_tokens: int | None = None,
) -> "BaseChatModel":
    """Return a LangChain chat model for the configured provider.

    Falls back to settings values for any un-specified arguments.
    """
    from ..config.loader import load_settings

    settings = load_settings()
    provider = provider or settings.llm.provider
    model = model or settings.llm.model
    temperature = temperature if temperature is not None else settings.llm.temperature
    max_tokens = max_tokens or settings.llm.max_tokens

    return _build_llm(provider, model, temperature, max_tokens)


def get_fast_llm() -> "BaseChatModel":
    """Return a cheaper/faster LLM for lightweight tasks (summarization, routing)."""
    from ..config.loader import load_settings

    settings = load_settings()
    return _build_llm(
        settings.llm.provider,
        settings.llm.fast_model,
        temperature=0,
        max_tokens=2048,
    )


def has_llm_credentials(provider: str | None = None) -> bool:
    """Return True if the required credentials/service for the provider are available."""
    import os
    from ..config.loader import load_settings

    p = (provider or load_settings().llm.provider).lower()

    if p == "anthropic":
        return bool(os.getenv("ANTHROPIC_API_KEY"))
    elif p == "ollama":
        # Ollama needs no key — just check if it's reachable
        try:
            import urllib.request
            base = os.getenv("OLLAMA_HOST", "http://localhost:11434")
            urllib.request.urlopen(f"{base}/api/tags", timeout=2)
            return True
        except Exception:
            return False
    elif p == "groq":
        return bool(os.getenv("GROQ_API_KEY"))
    elif p == "openai":
        return bool(os.getenv("OPENAI_API_KEY"))
    elif p == "openai_compat":
        return True  # assume user configured it
    return False


def _build_llm(
    provider: str,
    model: str,
    temperature: float,
    max_tokens: int,
) -> "BaseChatModel":
    """Instantiate the appropriate LangChain LLM."""
    p = provider.lower()

    if p == "anthropic":
        from langchain_anthropic import ChatAnthropic

        return ChatAnthropic(
            model=model,
            temperature=temperature,
            max_tokens=max_tokens,
        )

    elif p == "ollama":
        try:
            from langchain_ollama import ChatOllama
        except ImportError:
            raise ImportError(
                "langchain-ollama is not installed. "
                "Run: pip install langchain-ollama\n"
                "Also make sure Ollama is running: https://ollama.com"
            )
        return ChatOllama(
            model=model,
            temperature=temperature,
            num_predict=max_tokens,
        )

    elif p == "groq":
        try:
            from langchain_groq import ChatGroq
        except ImportError:
            raise ImportError(
                "langchain-groq is not installed. "
                "Run: pip install langchain-groq"
            )
        llm = ChatGroq(
            model=model,
            temperature=temperature,
            max_tokens=max_tokens,
        )
        # Groq free tier has aggressive rate limits — auto-retry on 429
        return llm.with_retry(
            retry_if_exception_type=(Exception,),
            wait_exponential_jitter=True,
            stop_after_attempt=4,
        )

    elif p == "openai":
        try:
            from langchain_openai import ChatOpenAI
        except ImportError:
            raise ImportError(
                "langchain-openai is not installed. "
                "Run: pip install langchain-openai"
            )
        return ChatOpenAI(
            model=model,
            temperature=temperature,
            max_tokens=max_tokens,
        )

    elif p == "openai_compat":
        # Any OpenAI-compatible endpoint (LM Studio, vLLM, Together.ai, etc.)
        import os

        try:
            from langchain_openai import ChatOpenAI
        except ImportError:
            raise ImportError("Run: pip install langchain-openai")

        base_url = os.getenv("OPENAI_API_BASE", "http://localhost:1234/v1")
        api_key = os.getenv("OPENAI_API_KEY", "not-needed")
        return ChatOpenAI(
            model=model,
            temperature=temperature,
            max_tokens=max_tokens,
            base_url=base_url,
            api_key=api_key,
        )

    else:
        raise ValueError(
            f"Unknown provider: {provider!r}. "
            "Supported: anthropic, ollama, groq, openai, openai_compat"
        )
