from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import urlsplit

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
    expose_docs: bool = True
    free_demo: bool = False
    llm_rpm_limit: int = 10
    llm_rpd_limit: int = 100
    llm_session_rpm_limit: int = 5
    llm_max_concurrent: int = 3
    new_sessions_per_minute: int = 12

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
        free_demo = _boolean(values, "DAILY_BREW_FREE_DEMO", False)
        if free_demo and mode != "production":
            raise ValueError("The free demo requires production access controls")
        origin = (values.get("DAILY_BREW_WEB_ORIGIN") or "").strip() or None
        if origin is None and free_demo:
            render_url = (values.get("RENDER_EXTERNAL_URL") or "").strip()
            if render_url:
                parts = urlsplit(render_url)
                if (
                    parts.scheme != "https"
                    or not parts.hostname
                    or not parts.hostname.endswith(".onrender.com")
                    or render_url != f"https://{parts.hostname}"
                ):
                    raise ValueError("Invalid Render HTTPS origin")
                origin = render_url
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

        expose_docs = _boolean(values, "DAILY_BREW_EXPOSE_DOCS", mode != "production")
        llm_rpm_limit = int(values.get("DAILY_BREW_LLM_RPM_LIMIT") or "10")
        llm_rpd_limit = int(values.get("DAILY_BREW_LLM_RPD_LIMIT") or "100")
        llm_session_rpm_limit = int(
            values.get("DAILY_BREW_LLM_SESSION_RPM_LIMIT") or "5"
        )
        llm_max_concurrent = int(values.get("DAILY_BREW_LLM_MAX_CONCURRENT") or "3")
        new_sessions_per_minute = int(
            values.get("DAILY_BREW_NEW_SESSIONS_PER_MINUTE") or "12"
        )
        if (
            min(
                llm_rpm_limit,
                llm_rpd_limit,
                llm_session_rpm_limit,
                llm_max_concurrent,
                new_sessions_per_minute,
            )
            < 1
        ):
            raise ValueError(
                "Demo rate and concurrency limits must be positive integers"
            )

        return cls(
            api_key=api_key,
            rate_limit_per_minute=limit,
            web_origin=origin,
            production=mode == "production",
            redis_url=redis_url,
            redis_namespace=values.get("DAILY_BREW_REDIS_NAMESPACE") or "daily-brew",
            login_limit=login_limit,
            staff_limit=staff_limit,
            expose_docs=expose_docs,
            free_demo=free_demo,
            llm_rpm_limit=llm_rpm_limit,
            llm_rpd_limit=llm_rpd_limit,
            llm_session_rpm_limit=llm_session_rpm_limit,
            llm_max_concurrent=llm_max_concurrent,
            new_sessions_per_minute=new_sessions_per_minute,
        )


def _boolean(values: dict[str, str | None], key: str, default: bool) -> bool:
    raw = (values.get(key) or "").strip().lower()
    if not raw:
        return default
    if raw not in {"true", "false"}:
        raise ValueError(f"{key} must be true or false")
    return raw == "true"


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
