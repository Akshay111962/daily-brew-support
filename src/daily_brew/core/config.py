from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

from dotenv import dotenv_values


@dataclass(frozen=True)
class Settings:
    log_level: str

    @classmethod
    def load(cls, env_file: Path = Path(".env")) -> Settings:
        key = "DAILY_BREW_LOG_LEVEL"
        values = dotenv_values(env_file, interpolate=False)
        level = os.environ.get(key, values.get(key, "INFO"))
        if level is None or level.upper() not in {
            "DEBUG",
            "INFO",
            "WARNING",
            "ERROR",
            "CRITICAL",
        }:
            raise ValueError(f"{key} must be DEBUG, INFO, WARNING, ERROR or CRITICAL")
        return cls(log_level=level.upper())


BASELINE_MODEL = "openai/gpt-oss-20b"


@dataclass(frozen=True)
class LLMSettings:
    model: str
    api_key: str = field(repr=False)

    @classmethod
    def load(cls, env_file: Path = Path(".env")) -> LLMSettings:
        values = {**dotenv_values(env_file, interpolate=False), **os.environ}
        if values.get("LLM_PROVIDER", "groq") != "groq":
            raise ValueError("The baseline requires LLM_PROVIDER=groq")
        if values.get("LLM_MODEL", BASELINE_MODEL) != BASELINE_MODEL:
            raise ValueError(f"The baseline requires LLM_MODEL={BASELINE_MODEL}")
        key = (values.get("LLM_API_KEY") or "").strip()
        if not key:
            raise ValueError("Live evaluation requires LLM_API_KEY")
        return cls(BASELINE_MODEL, key)
