# -*- coding: utf-8 -*-
"""Правила отчёта: константы и модель данных из nsi."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import FrozenSet

ROLE_TECHNOLOG = "Технолог"
ROLE_DEVELOPER = "Разработчик"
ROLE_TESTER = "Тестировщик"
ROLE_ORDER = (ROLE_TECHNOLOG, ROLE_DEVELOPER, ROLE_TESTER)

TYPE_FUNCTIONAL_TASK = "Функц. задача"
TYPE_TASK = "Задача"
TYPE_ERROR = "Ошибка"
TYPE_DEVOPS_REQUEST = "Запрос DevOps"
DEVOPS_PROJECT_TEAM = "Архитектура, DevOps"

SUMMARY_TYPE_TABS = [
    ("all", None),
    ("functional", TYPE_FUNCTIONAL_TASK),
    ("task", TYPE_TASK),
    ("error", TYPE_ERROR),
    ("devops", TYPE_DEVOPS_REQUEST),
]


@dataclass
class ReportRules:
    """Правила отчёта: наборы статусов, типы WP и параметры из схемы nsi."""

    completed_statuses: FrozenSet[str] = field(default_factory=frozenset)
    in_progress_statuses: FrozenSet[str] = field(default_factory=frozenset)
    no_tech_statuses: FrozenSet[str] = field(default_factory=frozenset)
    no_dev_statuses: FrozenSet[str] = field(default_factory=frozenset)
    no_test_statuses: FrozenSet[str] = field(default_factory=frozenset)
    debt_blocked_statuses: FrozenSet[str] = field(default_factory=frozenset)
    no_tech_excluded_projects: FrozenSet[str] = field(default_factory=frozenset)
    no_tech_excluded_project_teams: FrozenSet[str] = field(
        default_factory=lambda: frozenset({"Архитектура, DevOps"}),
    )
    report_work_package_types: FrozenSet[str] = field(default_factory=frozenset)
    parent_optional_types: FrozenSet[str] = field(default_factory=frozenset)
    structure_task_types: FrozenSet[str] = field(default_factory=frozenset)
    stale_scope_days: int = 365
    metrics_min_created: datetime = datetime(2026, 1, 1)
    metrics_min_created_display: str = "01.01.2026"
    manager_status_columns: list[dict] = field(default_factory=list)
    manager_status_by_name: dict[str, str] = field(default_factory=dict)

    @classmethod
    def load(cls, conn) -> ReportRules:
        """Загружает правила из nsi через repository."""
        from report.repository.rules import load_report_rules

        return load_report_rules(conn)


_ATTR_MAP = {
    "COMPLETED_STATUSES": "completed_statuses",
    "IN_PROGRESS_STATUSES": "in_progress_statuses",
    "NO_TECH_STATUSES": "no_tech_statuses",
    "NO_DEV_STATUSES": "no_dev_statuses",
    "NO_TEST_STATUSES": "no_test_statuses",
    "DEBT_BLOCKED_STATUSES": "debt_blocked_statuses",
    "NO_TECH_EXCLUDED_PROJECTS": "no_tech_excluded_projects",
    "REPORT_WORK_PACKAGE_TYPES": "report_work_package_types",
    "PARENT_OPTIONAL_TYPES": "parent_optional_types",
    "STRUCTURE_TASK_TYPES": "structure_task_types",
    "STALE_SCOPE_DAYS": "stale_scope_days",
    "METRICS_MIN_CREATED_DATE": "metrics_min_created",
    "METRICS_MIN_CREATED_DISPLAY": "metrics_min_created_display",
    "MANAGER_STATUS_COLUMNS": "manager_status_columns",
    "MANAGER_STATUS_BY_NAME": "manager_status_by_name",
}


def _bind_rule_constants() -> None:
    """Заполняет nsi-константы модуля за один проход."""
    from report.repository.rules import get_cached_report_rules

    rules = get_cached_report_rules()
    module_globals = globals()
    for export_name, attr in _ATTR_MAP.items():
        if export_name not in module_globals:
            module_globals[export_name] = getattr(rules, attr)


def __getattr__(name: str):
    """Лениво резолвит константы правил из cached ReportRules."""
    attr = _ATTR_MAP.get(name)
    if attr:
        _bind_rule_constants()
        return globals()[name]
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
