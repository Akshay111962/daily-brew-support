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
    production: bool = False
    redis_url: str | None = field(default=None, repr=False)
    redis_namespace: str = "daily-brew"
    login_limit: int = 10
    staff_limit: int = 180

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
        mode = values.get("DAILY_BREW_MODE") or "development"
        if mode not in {"development", "production"}:
            raise ValueError("DAILY_BREW_MODE must be development or production")
        origin = (values.get("DAILY_BREW_WEB_ORIGIN") or "").strip() or None
        redis_url = (values.get("DAILY_BREW_REDIS_URL") or "").strip() or None
        if mode == "production" and (
            not redis_url
            or not origin
            or not origin.startswith("https://")
            or not api_key
        ):
            raise ValueError(
                "Production requires Redis, an HTTPS origin and an API key"
            )
        login_limit = int(values.get("DAILY_BREW_LOGIN_LIMIT_PER_MINUTE") or "10")
        staff_limit = int(values.get("DAILY_BREW_STAFF_LIMIT_PER_MINUTE") or "180")
        if min(login_limit, staff_limit) < 1:
            raise ValueError("Staff rate limits must be positive integers")
        return cls(
            api_key=api_key,
            rate_limit_per_minute=limit,
            web_origin=origin,
            production=mode == "production",
            redis_url=redis_url,
            redis_namespace=values.get("DAILY_BREW_REDIS_NAMESPACE") or "daily-brew",
            login_limit=login_limit,
            staff_limit=staff_limit,
        )


DEFAULT_SUPPORT_DB_PATH = Path("data/support.sqlite3")
DEFAULT_BUSINESS_DB_PATH = Path("data/business.sqlite3")
DEFAULT_ORDERS_CSV_PATH = Path("data/orders.csv")
DEFAULT_TICKETS_CSV_PATH = Path("data/tickets.csv")


@dataclass(frozen=True)
class SupportSettings:
    staff_api_key: str | None = field(default=None, repr=False)
    db_path: Path = DEFAULT_SUPPORT_DB_PATH
    orders_csv_path: Path = DEFAULT_ORDERS_CSV_PATH
    tickets_csv_path: Path = DEFAULT_TICKETS_CSV_PATH
    business_db_path: Path = DEFAULT_BUSINESS_DB_PATH

    @classmethod
    def load(cls, env_file: Path = Path(".env")) -> SupportSettings:
        values = {**dotenv_values(env_file, interpolate=False), **os.environ}
        raw_key = (values.get("SUPPORT_STAFF_API_KEY") or "").strip()
        staff_api_key = raw_key or None
        raw_db = (values.get("DAILY_BREW_SUPPORT_DB_PATH") or "").strip()
        db_path = Path(raw_db) if raw_db else DEFAULT_SUPPORT_DB_PATH
        raw_biz_db = (values.get("DAILY_BREW_BUSINESS_DB_PATH") or "").strip()
        business_db_path = Path(raw_biz_db) if raw_biz_db else DEFAULT_BUSINESS_DB_PATH
        raw_orders = (values.get("DAILY_BREW_ORDERS_CSV_PATH") or "").strip()
        orders_csv = Path(raw_orders) if raw_orders else DEFAULT_ORDERS_CSV_PATH
        raw_tickets = (values.get("DAILY_BREW_TICKETS_CSV_PATH") or "").strip()
        tickets_csv = Path(raw_tickets) if raw_tickets else DEFAULT_TICKETS_CSV_PATH
        return cls(
            staff_api_key=staff_api_key,
            db_path=db_path,
            orders_csv_path=orders_csv,
            tickets_csv_path=tickets_csv,
            business_db_path=business_db_path,
        )
