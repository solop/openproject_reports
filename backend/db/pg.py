# -*- coding: utf-8 -*-
"""Обёртка над psycopg2 (ленивый импорт)."""

from __future__ import annotations

from typing import Any, Tuple

_PG: tuple[Any, Any] | None = None


def pg() -> Tuple[Any, Any]:
    global _PG
    if _PG is not None:
        return _PG
    try:
        import psycopg2
        import psycopg2.extras
    except ImportError as exc:
        raise SystemExit(
            "Установите драйвер PostgreSQL: pip install psycopg2-binary\n"
            "(рекомендуется Python 3.11–3.13)"
        ) from exc
    _PG = (psycopg2, psycopg2.extras)
    return _PG


def connect(dsn: str):
    psycopg2, _ = pg()
    return psycopg2.connect(dsn, connect_timeout=10)


def jsonb(value: Any):
    _, extras = pg()
    return extras.Json(value)


def execute_batch(cur, sql: str, rows: list, *, page_size: int = 500) -> None:
    _, extras = pg()
    extras.execute_batch(cur, sql, rows, page_size=page_size)
