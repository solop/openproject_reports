# -*- coding: utf-8 -*-
"""Сборка manifest JSON: навигация, справка и метаданные отчёта."""

from __future__ import annotations

from report.domain.dates import format_manifest_generated_at
from typing import Any

from report.rules import (
    METRICS_MIN_CREATED_DISPLAY,
    PARENT_OPTIONAL_TYPES,
    REPORT_WORK_PACKAGE_TYPES,
    STALE_SCOPE_DAYS,
)


def format_quoted_list(items) -> str:
    return ", ".join(f"«{item}»" for item in sorted(items))


def build_nav_groups() -> list[dict]:
    return [
        {
            "label": "Отчёты руководителя",
            "collapsible": False,
            "items": [
                {"id": "report-week", "title": "Отчёт за неделю"},
                {"id": "report-month", "title": "Отчёт за месяц"},
            ],
        },
        {
            "label": "Сводка",
            "collapsible": False,
            "items": [
                {"id": "projects", "title": "Проекты × статусы"},
                {"id": "teams", "title": "Проектные команды × статусы"},
                {"id": "authors", "title": "Авторы × статусы"},
                {"id": "exec-projects", "title": "Исполнители × проекты"},
                {"id": "completed-work", "title": "Отчет по исполнителям"},
                {"id": "completed-work-projects", "title": "Отчет по проектам"},
            ],
        },
        {
            "label": "Пробелы ведения",
            "collapsible": False,
            "items": [
                {"id": "no-dev", "title": "Без разработчика"},
                {"id": "no-tech", "title": "Без технолога"},
                {"id": "no-test", "title": "Без тестировщика"},
                {"id": "violations", "title": "Нарушение иерархии"},
            ],
        },
        {
            "label": "Риски",
            "collapsible": True,
            "collapsed": False,
            "items": [
                {"id": "debt-blocked", "title": "Тех. долг / стоп"},
                {"id": "stale-2w", "title": "Без смены статуса > 2 нед."},
                {"id": "stale-1m", "title": "Без смены статуса > 1 мес."},
            ],
        },
        {
            "label": "Регрессии",
            "collapsible": False,
            "items": [
                {"id": "regressions-tech", "title": "Регрессии по технологам"},
                {"id": "regressions-dev", "title": "Регрессии по разработчикам"},
            ],
        },
        {
            "label": "Рейтинги",
            "collapsible": True,
            "collapsed": False,
            "items": [
                {"id": "rating-tech", "title": "Рейтинг технологов"},
                {"id": "rating-dev", "title": "Рейтинг разработчиков"},
                {"id": "rating-test", "title": "Рейтинг тестировщиков"},
            ],
        },
        {
            "label": "Справка",
            "collapsible": False,
            "items": [{"id": "help", "title": "Справка"}],
        },
        {
            "label": "Настройки",
            "collapsible": False,
            "items": [{"id": "settings-teams", "title": "Проектные команды"}],
        },
    ]


def flatten_nav_sections(nav_groups: list[dict]) -> list[dict]:
    return [item for group in nav_groups for item in group["items"]]


def build_manifest(meta: dict[str, Any], stats: dict[str, Any]) -> dict[str, Any]:
    from report.help_sections import build_help_sections

    nav_groups = build_nav_groups()
    manifest_meta = {
        "source": meta.get("zip_path") or "PostgreSQL source",
        "exported_at": meta.get("exported_at"),
        "generated_at": format_manifest_generated_at(),
        "total_tasks_all": stats.get("total_tasks_report"),
        "total_tasks_in_source": stats.get("total_tasks_all"),
        "work_package_types": sorted(REPORT_WORK_PACKAGE_TYPES),
        "parent_optional_types": sorted(PARENT_OPTIONAL_TYPES),
        "violations_missing_parent": stats.get("violations_missing_parent", 0),
        "status_history_tasks": stats.get("status_history_tasks", 0),
        "status_change_events": stats.get("status_change_events", 0),
        "tasks_without_status_history": stats.get("tasks_without_status_history", 0),
        "stale_scope_days": STALE_SCOPE_DAYS,
        "metrics_min_created_display": METRICS_MIN_CREATED_DISPLAY,
        "structure_tasks_count": stats.get("structure_tasks_count", 0),
    }
    return {
        "version": 1,
        "meta": manifest_meta,
        "sections": flatten_nav_sections(nav_groups),
        "nav_groups": nav_groups,
        "help": build_help_sections(),
    }
