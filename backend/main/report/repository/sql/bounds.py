# -*- coding: utf-8 -*-
"""Фрагменты SQL: фильтры статусов и границы created_at."""

from __future__ import annotations

from datetime import datetime
from typing import Any


def status_filter_sql(allowed: frozenset[str]) -> str:
    """AND-фрагмент по списку допустимых статусов."""
    if not allowed:
        return ""
    return "AND t.status_name = ANY(%s)"


def created_bounds_sql(
    rules,
    *,
    created_from: datetime | None = None,
    created_to: datetime | None = None,
) -> tuple[str, list[Any]]:
    """Условие created_at для WHERE (без ведущего AND)."""
    if created_from is not None and created_to is not None:
        return "t.created_at >= %s AND t.created_at <= %s", [created_from, created_to]
    return "t.created_at >= %s", [rules.metrics_min_created]
