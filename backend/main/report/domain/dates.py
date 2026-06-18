# -*- coding: utf-8 -*-
"""Даты, периоды и форматирование для отчёта."""

from __future__ import annotations

from datetime import date, datetime, timedelta

# Ключи пресетов фильтра периода (совпадают с frontend preset ids).
PRESET_7D = "7d"
PRESET_14D = "14d"
PRESET_30D = "30d"
PRESET_MONTH_CURRENT = "month-current"
PRESET_MONTH_PREV = "month-prev"
PRESET_WEEK = "week"

# Формат query-параметров from/to в API.
API_DATE_FORMAT = "%Y-%m-%d"

# Формат метки «сгенерировано» в manifest.
MANIFEST_GENERATED_FORMAT = "%d.%m.%Y %H:%M"


def parse_iso_datetime(value: str | None) -> datetime | None:
    """Преобразует ISO-строку (Z или offset) в naive local datetime."""
    if not value:
        return None
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00")).astimezone().replace(tzinfo=None)
    except ValueError:
        return None


def parse_date_param(value: str | None, end_of_day: bool = False) -> datetime | None:
    """Разбирает query-параметр YYYY-MM-DD в datetime (начало или конец дня)."""
    if not value:
        return None
    try:
        dt = datetime.strptime(value, API_DATE_FORMAT)
    except ValueError:
        return None
    if end_of_day:
        return dt.replace(hour=23, minute=59, second=59, microsecond=999999)
    return dt.replace(hour=0, minute=0, second=0, microsecond=0)


def naive_local_datetime(dt: datetime | None) -> datetime | None:
    """Приводит aware datetime к naive local (для сравнения с replay-снимками)."""
    if dt is None:
        return None
    if dt.tzinfo is not None:
        return dt.astimezone().replace(tzinfo=None)
    return dt


def format_iso_z(value: datetime | None) -> str:
    """datetime → ISO UTC с суффиксом Z; для пустого значения — пустая строка."""
    if not isinstance(value, datetime):
        return ""
    return value.isoformat().replace("+00:00", "Z")


def format_iso_z_optional(value: datetime | None) -> str | None:
    """datetime → ISO UTC с суффиксом Z; для пустого значения — None."""
    if not isinstance(value, datetime):
        return None
    return value.isoformat().replace("+00:00", "Z")


def format_created_ts_iso(created_at: datetime | None) -> str | None:
    """Поле created_at из БД → ISO строка для task.created_ts."""
    if not isinstance(created_at, datetime):
        return None
    return created_at.isoformat().replace("+00:00", "Z")


def format_status_event_timestamp(ts: datetime | None) -> tuple[str, str | None]:
    """Форматирует timestamptz события статуса: (display, iso) для API."""
    if not isinstance(ts, datetime):
        return "—", None
    if ts.tzinfo is not None:
        local = ts.astimezone().replace(tzinfo=None)
        iso = ts.astimezone().isoformat().replace("+00:00", "Z")
    else:
        local = ts
        iso = ts.isoformat()
    return format_ru_datetime(local), iso


def format_ru_date(dt: datetime) -> str:
    """Форматирует дату в dd.mm.yyyy."""
    return dt.strftime("%d.%m.%Y")


def format_ru_date_value(value: date | datetime | None) -> str:
    """Форматирует дату или «—», если значение пустое."""
    if value is None:
        return "—"
    if isinstance(value, datetime):
        return format_ru_date(value)
    return value.strftime("%d.%m.%Y")


def format_ru_datetime(dt: datetime) -> str:
    """Форматирует дату-время в dd.mm.yyyy hh:mm."""
    return dt.strftime("%d.%m.%Y %H:%M")


def format_manifest_generated_at(ref: datetime | None = None) -> str:
    """Метка времени генерации manifest."""
    return (ref or datetime.now()).strftime(MANIFEST_GENERATED_FORMAT)


def day_start(d: datetime) -> datetime:
    """Начало календарного дня."""
    return datetime(d.year, d.month, d.day)


def day_end(d: datetime) -> datetime:
    """Конец календарного дня (23:59:59.999999)."""
    return datetime(d.year, d.month, d.day, 23, 59, 59, 999999)


def preset_ranges(ref: datetime) -> dict[str, tuple[datetime, datetime]]:
    """Стандартные периоды фильтра относительно reference date."""
    return {
        PRESET_7D: (day_start(ref - timedelta(days=6)), day_end(ref)),
        PRESET_14D: (day_start(ref - timedelta(days=13)), day_end(ref)),
        PRESET_30D: (day_start(ref - timedelta(days=29)), day_end(ref)),
        PRESET_MONTH_CURRENT: (datetime(ref.year, ref.month, 1), day_end(ref)),
        PRESET_MONTH_PREV: (
            datetime(ref.year, ref.month - 1, 1) if ref.month > 1 else datetime(ref.year - 1, 12, 1),
            datetime(ref.year, ref.month, 1) - timedelta(microseconds=1),
        ),
        PRESET_WEEK: (day_start(ref - timedelta(days=6)), day_end(ref)),
    }
