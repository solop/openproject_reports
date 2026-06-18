# -*- coding: utf-8 -*-
"""Разбор дат и timestamp из JSON OpenProject."""

from __future__ import annotations

from datetime import date, datetime
from typing import Any, Optional


def parse_ts(value: Optional[str]) -> Optional[datetime]:
    """ISO-строка → datetime (aware, как в API OpenProject)."""
    if not value:
        return None
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None


def parse_date(value: Any) -> Optional[date]:
    """Значение startDate/dueDate → date или None."""
    if not value:
        return None
    if isinstance(value, date) and not isinstance(value, datetime):
        return value
    text = str(value).strip()
    if not text:
        return None
    try:
        return date.fromisoformat(text[:10])
    except ValueError:
        return None
