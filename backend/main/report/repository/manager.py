# -*- coding: utf-8 -*-
"""SQL-репозиторий отчётов руководителя."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from report.domain.dates import preset_ranges
from report.repository.manager_period import build_manager_period_report
from report.repository.manager_snapshot import fetch_manager_snapshot
from report.repository.manager_summary_previous import (
    attach_month_summary_previous,
    attach_week_summary_previous,
)
from report.rules import ReportRules

# Допустимые значения query-параметра period в GET /api/report/manager
_VALID_PERIODS = frozenset({"week", "month", "month-current", "month-prev"})


def fetch_manager_report(conn, period: str, ref: datetime | None = None) -> dict[str, Any]:
    """Строит только запрошенный period; snapshot считается один раз."""
    period = (period or "week").strip()
    if period not in _VALID_PERIODS:
        raise ValueError(f"Неизвестный period: {period}")

    ref = ref or datetime.now()  # опорная дата «сейчас» для stale и подписи периода
    rules = ReportRules.load(conn)  # пороги статусов, исключения проектов, колонки матрицы
    snapshot = fetch_manager_snapshot(conn, rules, ref)  # метрики карточек «на сейчас»
    ranges = preset_ranges(ref)  # week, month-current, month-prev — границы календарных периодов

    if period == "week":
        report = build_manager_period_report(
            conn,
            snapshot,
            rules,
            ref,
            ranges["week"][0],  # from_dt
            ranges["week"][1],  # to_dt
            "Последние 7 календарных дней",
        )
        attach_week_summary_previous(conn, report, rules, ref)  # summary_previous для дельт в карточках
        return {"section": "report-week", "period": "week", "report": report}

    if period == "month":
        month_current = build_manager_period_report(
            conn,
            snapshot,
            rules,
            ref,
            ranges["month-current"][0],
            ranges["month-current"][1],
            "Текущий календарный месяц",
        )
        attach_month_summary_previous(conn, month_current, rules)
        month_prev = build_manager_period_report(
            conn,
            snapshot,
            rules,
            ref,
            ranges["month-prev"][0],
            ranges["month-prev"][1],
            "Предыдущий календарный месяц",
        )
        return {
            "section": "report-month",
            "period": "month",
            "month_current": month_current,
            "month_prev": month_prev,
        }

    if period == "month-current":
        report = build_manager_period_report(
            conn,
            snapshot,
            rules,
            ref,
            ranges["month-current"][0],
            ranges["month-current"][1],
            "Текущий календарный месяц",
        )
        attach_month_summary_previous(conn, report, rules)
        return {"section": "report-month-current", "period": period, "report": report}

    report = build_manager_period_report(
        conn,
        snapshot,
        rules,
        ref,
        ranges["month-prev"][0],
        ranges["month-prev"][1],
        "Предыдущий календарный месяц",
    )
    return {"section": "report-month-prev", "period": period, "report": report}
