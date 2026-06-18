# -*- coding: utf-8 -*-
"""SQL-репозиторий пустых ролей исполнителей (no-dev / no-tech / no-test)."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from report.repository.sql.bounds import created_bounds_sql, status_filter_sql
from report.rules import ReportRules, TYPE_FUNCTIONAL_TASK

_GAPS_SECTIONS = frozenset({"no-dev", "no-tech", "no-test"})

_SECTION_CONFIG = {
    "no-dev": {
        "role_col": "developer_name",
        "status_attr": "no_dev_statuses",
        "excluded_attr": None,
        "skip_developer_for_functional": True,
    },
    "no-tech": {
        "role_col": "technologist_name",
        "status_attr": "no_tech_statuses",
        "excluded_attr": "no_tech_excluded_projects",
        "excluded_teams_attr": "no_tech_excluded_project_teams",
        "skip_developer_for_functional": False,
    },
    "no-test": {
        "role_col": "tester_name",
        "status_attr": "no_test_statuses",
        "excluded_attr": None,
        "skip_developer_for_functional": False,
    },
}

SQL_UNASSIGNED_TOTAL = """
SELECT COUNT(*)::INTEGER
FROM report.task t
WHERE {created_bounds}
  AND t.{role_col} IN ('', '—')
  {status_filter}
  {type_filter}
  {project_filter}
  {project_team_filter}
"""

SQL_UNASSIGNED_IDS = """
SELECT t.work_package_id
FROM report.task t
WHERE {created_bounds}
  AND t.{role_col} IN ('', '—')
  {status_filter}
  {type_filter}
  {project_filter}
  {project_team_filter}
ORDER BY t.work_package_id
"""

SQL_UNASSIGNED_BY_PROJECT = """
SELECT t.project_name, array_agg(t.work_package_id ORDER BY t.work_package_id) AS task_ids
FROM report.task t
WHERE {created_bounds}
  AND t.{role_col} IN ('', '—')
  {status_filter}
  {type_filter}
  {project_filter}
  {project_team_filter}
GROUP BY t.project_name
ORDER BY COUNT(*) DESC, t.project_name
"""


def _resolve_section(section: str) -> dict[str, Any]:
    if section not in _GAPS_SECTIONS:
        raise ValueError(f"Неизвестный раздел unassigned: {section}")
    return _SECTION_CONFIG[section]


def _sql_unassigned_clauses(
    rules: ReportRules,
    *,
    role_col: str,
    allowed_statuses: frozenset[str],
    excluded_projects: frozenset[str],
    excluded_project_teams: frozenset[str] | None = None,
    skip_developer_for_functional: bool,
) -> tuple[str, str, str, str, str, list[Any]]:
    status_filter = status_filter_sql(allowed_statuses)
    type_filter = ""
    project_filter = ""
    project_team_filter = ""
    extra: list[Any] = []
    if allowed_statuses:
        extra.append(list(allowed_statuses))
    if skip_developer_for_functional:
        type_filter = "AND NOT (t.type_name = %s)"
        extra.append(TYPE_FUNCTIONAL_TASK)
    if excluded_projects:
        project_filter = "AND NOT (t.project_name = ANY(%s))"
        extra.append(list(excluded_projects))
    if excluded_project_teams:
        project_team_filter = "AND NOT (t.project_team = ANY(%s))"
        extra.append(list(excluded_project_teams))
    return role_col, status_filter, type_filter, project_filter, project_team_filter, extra


def _section_exclusions(cfg: dict[str, Any], rules: ReportRules) -> tuple[frozenset[str], frozenset[str]]:
    excluded_attr = cfg.get("excluded_attr")
    excluded_teams_attr = cfg.get("excluded_teams_attr")
    excluded_projects = getattr(rules, excluded_attr) if excluded_attr else frozenset()
    excluded_teams = getattr(rules, excluded_teams_attr) if excluded_teams_attr else frozenset()
    return excluded_projects, excluded_teams


def _fetch_unassigned_summary(
    conn,
    rules: ReportRules,
    *,
    role_col: str,
    allowed_statuses: frozenset[str],
    excluded_projects: frozenset[str] | None = None,
    excluded_project_teams: frozenset[str] | None = None,
    skip_developer_for_functional: bool = False,
    created_from: datetime | None = None,
    created_to: datetime | None = None,
) -> dict[str, Any]:
    excluded = excluded_projects or frozenset()
    excluded_teams = excluded_project_teams or frozenset()
    col, status_filter, type_filter, project_filter, project_team_filter, extra = _sql_unassigned_clauses(
        rules,
        role_col=role_col,
        allowed_statuses=allowed_statuses,
        excluded_projects=excluded,
        excluded_project_teams=excluded_teams,
        skip_developer_for_functional=skip_developer_for_functional,
    )
    created_bounds, created_params = created_bounds_sql(
        rules,
        created_from=created_from,
        created_to=created_to,
    )
    params: list[Any] = [*created_params, *extra]
    sql_total = SQL_UNASSIGNED_TOTAL.format(
        created_bounds=created_bounds,
        role_col=col,
        status_filter=status_filter,
        type_filter=type_filter,
        project_filter=project_filter,
        project_team_filter=project_team_filter,
    )
    sql_rows = SQL_UNASSIGNED_BY_PROJECT.format(
        created_bounds=created_bounds,
        role_col=col,
        status_filter=status_filter,
        type_filter=type_filter,
        project_filter=project_filter,
        project_team_filter=project_team_filter,
    )
    with conn.cursor() as cur:
        cur.execute(sql_total, params)
        total = int(cur.fetchone()[0])
        cur.execute(sql_rows, params)
        rows = cur.fetchall()
    return {
        "total": total,
        "rows": [
            {
                "project": project,
                "count": len(task_ids),
                "task_ids": [int(tid) for tid in task_ids],
            }
            for project, task_ids in rows
        ],
    }


def fetch_unassigned_summary(
    conn,
    rules: ReportRules,
    *,
    section: str,
) -> dict[str, Any]:
    """
    Агрегат для раздела пробелов: total, rows[{project, count, task_ids}].

    section: no-dev | no-tech | no-test
    """
    cfg = _resolve_section(section)
    allowed = getattr(rules, cfg["status_attr"])
    excluded_projects, excluded_teams = _section_exclusions(cfg, rules)
    return _fetch_unassigned_summary(
        conn,
        rules,
        role_col=cfg["role_col"],
        allowed_statuses=allowed,
        excluded_projects=excluded_projects,
        excluded_project_teams=excluded_teams,
        skip_developer_for_functional=cfg["skip_developer_for_functional"],
    )


def fetch_unassigned_ids(
    conn,
    rules: ReportRules,
    *,
    section: str,
    created_from: datetime | None = None,
    created_to: datetime | None = None,
) -> list[int]:
    """Id задач с пустой ролью; опционально только созданные в периоде."""
    cfg = _resolve_section(section)
    allowed = getattr(rules, cfg["status_attr"])
    excluded_projects, excluded_teams = _section_exclusions(cfg, rules)

    col, status_filter, type_filter, project_filter, project_team_filter, extra = _sql_unassigned_clauses(
        rules,
        role_col=cfg["role_col"],
        allowed_statuses=allowed,
        excluded_projects=excluded_projects,
        excluded_project_teams=excluded_teams,
        skip_developer_for_functional=cfg["skip_developer_for_functional"],
    )
    created_bounds, created_params = created_bounds_sql(
        rules,
        created_from=created_from,
        created_to=created_to,
    )
    params: list[Any] = [*created_params, *extra]
    sql = SQL_UNASSIGNED_IDS.format(
        created_bounds=created_bounds,
        role_col=col,
        status_filter=status_filter,
        type_filter=type_filter,
        project_filter=project_filter,
        project_team_filter=project_team_filter,
    )
    with conn.cursor() as cur:
        cur.execute(sql, params)
        return [int(row[0]) for row in cur.fetchall()]
