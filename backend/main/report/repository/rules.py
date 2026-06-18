# -*- coding: utf-8 -*-
"""Загрузка правил отчёта из схемы nsi."""

from __future__ import annotations

from functools import lru_cache

from db.config import database_url
from db.pg import connect
from report.rules import ReportRules


def load_report_rules(conn) -> ReportRules:
    """Читает все правила из nsi в объект ReportRules."""
    rules = ReportRules()
    with conn.cursor() as cur:
        _load_status_sets(cur, rules)
        _load_wp_types(cur, rules)
        _load_excluded_projects(cur, rules)
        _load_params(cur, rules)
        _load_manager_columns(cur, rules)
    rules.manager_status_by_name = {
        c["status"]: c["id"]
        for c in rules.manager_status_columns
        if c.get("status")
    }
    return rules


def _load_status_sets(cur, rules: ReportRules) -> None:
    """Читает nsi.status_set → completed, no_dev, debt_blocked и др."""
    cur.execute(
        """
        SELECT s.code, array_agg(m.status_name ORDER BY m.status_name)
        FROM nsi.status_set s
        JOIN nsi.status_set_member m ON m.set_code = s.code
        GROUP BY s.code
        """
    )
    mapping = {
        "completed": "completed_statuses",
        "in_progress": "in_progress_statuses",
        "no_tech": "no_tech_statuses",
        "no_dev": "no_dev_statuses",
        "no_test": "no_test_statuses",
        "debt_blocked": "debt_blocked_statuses",
    }
    for code, names in cur.fetchall():
        attr = mapping.get(code)
        if attr:
            setattr(rules, attr, frozenset(names or []))


def _load_wp_types(cur, rules: ReportRules) -> None:
    """Читает nsi.wp_type_rule: типы в отчёте, структуре, без родителя."""
    cur.execute(
        """
        SELECT type_name, in_report, in_structure, parent_optional
        FROM nsi.wp_type_rule
        """
    )
    report_types: set[str] = set()
    structure_types: set[str] = set()
    parent_optional: set[str] = set()
    for name, in_report, in_structure, optional in cur.fetchall():
        if in_report:
            report_types.add(name)
        if in_structure:
            structure_types.add(name)
        if optional:
            parent_optional.add(name)
    rules.report_work_package_types = frozenset(report_types)
    rules.structure_task_types = frozenset(structure_types)
    rules.parent_optional_types = frozenset(parent_optional)


def _load_excluded_projects(cur, rules: ReportRules) -> None:
    """Проекты, исключённые из метрики «без технолога»."""
    cur.execute(
        """
        SELECT p.name
        FROM nsi.excluded_project e
        JOIN nsi.ref_project p ON p.id = e.project_id
        """
    )
    rules.no_tech_excluded_projects = frozenset(row[0] for row in cur.fetchall())


def _load_params(cur, rules: ReportRules) -> None:
    """Скалярные параметры из nsi.report_param."""
    cur.execute("SELECT key, value_text, value_int, value_ts FROM nsi.report_param")
    for key, text, num, ts in cur.fetchall():
        if key == "stale_scope_days" and num is not None:
            rules.stale_scope_days = int(num)
        elif key == "metrics_min_created_display" and text:
            rules.metrics_min_created_display = text
        elif key == "metrics_min_created" and ts is not None:
            rules.metrics_min_created = ts.replace(tzinfo=None)
        elif key == "no_tech_excluded_project_teams" and text:
            rules.no_tech_excluded_project_teams = frozenset(
                part.strip() for part in text.split(";") if part.strip()
            )


def _load_manager_columns(cur, rules: ReportRules) -> None:
    """Колонки таблицы статусов в отчёте руководителя."""
    cur.execute(
        """
        SELECT column_id, label, short_label, source_kind, status_name, sort_order
        FROM nsi.manager_status_column
        ORDER BY sort_order
        """
    )
    rules.manager_status_columns = [
        {
            "id": row[0],
            "label": row[1],
            "short": row[2],
            "source": row[3],
            "status": row[4],
        }
        for row in cur.fetchall()
    ]


@lru_cache(maxsize=1)
def get_cached_report_rules() -> ReportRules:
    """Правила из nsi; одно подключение на процесс."""
    conn = connect(database_url())
    try:
        return load_report_rules(conn)
    finally:
        conn.close()
