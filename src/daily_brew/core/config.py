from __future__ import annotations

import os
from dataclasses import dataclass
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
