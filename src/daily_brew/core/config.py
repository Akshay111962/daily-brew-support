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


@dataclass(frozen=True)
class APISettings:
    api_key: str | None = field(default=None, repr=False)
    rate_limit_per_minute: int = 30
    web_origin: str | None = None

    @classmethod
    def load(cls, env_file: Path = Path(".env")) -> APISettings:
        values = {**dotenv_values(env_file, interpolate=False), **os.environ}
        raw_key = (values.get("DAILY_BREW_API_KEY") or "").strip()
        api_key = raw_key or None
        raw_limit = (values.get("DAILY_BREW_RATE_LIMIT_PER_MINUTE") or "30").strip()
        try:
            limit = int(raw_limit)
        except ValueError as exc:
            raise ValueError(
                "DAILY_BREW_RATE_LIMIT_PER_MINUTE must be a positive integer"
            ) from exc
        if limit < 1:
            raise ValueError(
                "DAILY_BREW_RATE_LIMIT_PER_MINUTE must be a positive integer"
            )
        return cls(
            api_key=api_key,
            rate_limit_per_minute=limit,
            web_origin=(values.get("DAILY_BREW_WEB_ORIGIN") or "").strip() or None,
        )


DEFAULT_SUPPORT_DB_PATH = Path("data/support.sqlite3")
DEFAULT_ORDERS_CSV_PATH = Path("data/orders.csv")
DEFAULT_TICKETS_CSV_PATH = Path("data/tickets.csv")


@dataclass(frozen=True)
class SupportSettings:
    staff_api_key: str | None = field(default=None, repr=False)
    db_path: Path = DEFAULT_SUPPORT_DB_PATH
    orders_csv_path: Path = DEFAULT_ORDERS_CSV_PATH
    tickets_csv_path: Path = DEFAULT_TICKETS_CSV_PATH

    @classmethod
    def load(cls, env_file: Path = Path(".env")) -> SupportSettings:
        values = {**dotenv_values(env_file, interpolate=False), **os.environ}
        raw_key = (values.get("SUPPORT_STAFF_API_KEY") or "").strip()
        staff_api_key = raw_key or None
        raw_db = (values.get("DAILY_BREW_SUPPORT_DB_PATH") or "").strip()
        db_path = Path(raw_db) if raw_db else DEFAULT_SUPPORT_DB_PATH
        raw_orders = (values.get("DAILY_BREW_ORDERS_CSV_PATH") or "").strip()
        orders_csv = Path(raw_orders) if raw_orders else DEFAULT_ORDERS_CSV_PATH
        raw_tickets = (values.get("DAILY_BREW_TICKETS_CSV_PATH") or "").strip()
        tickets_csv = Path(raw_tickets) if raw_tickets else DEFAULT_TICKETS_CSV_PATH
        return cls(
            staff_api_key=staff_api_key,
            db_path=db_path,
            orders_csv_path=orders_csv,
            tickets_csv_path=tickets_csv,
        )
