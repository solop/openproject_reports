# -*- coding: utf-8 -*-
"""SQL-репозиторий матриц статусов."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from report.domain.wp_type_filter import sql_in_report_predicate, sql_join_wp_type_rule
from report.repository.sql.assembly import assemble_status_stats_rows
from report.rules import TYPE_DEVOPS_REQUEST, ReportRules, SUMMARY_TYPE_TABS

_STATUS_STATS_GROUP_KEYS = {
    "project": "by_project",
    "project_team": "by_project_team",
    "author": "by_author",
}

_STATUS_STATS_GROUP_COL = {
    "project": "project_name",
    "project_team": "project_team",
    "author": "author_name",
}

_STATUS_STATS_HITS_TAIL = """,
new_hits AS (
    SELECT grp, 'new'::TEXT AS column_id, work_package_id
    FROM report_tasks
    WHERE created_at >= %(from_dt)s AND created_at <= %(to_dt)s
),
status_hits AS (
    SELECT DISTINCT
        rt.grp,
        m.column_id,
        e.work_package_id
    FROM report.status_event e
    JOIN report_tasks rt ON rt.work_package_id = e.work_package_id
    JOIN nsi.manager_status_column m
        ON m.status_name = e.to_status AND m.source_kind = 'status'
    WHERE e.changed_at >= %(from_dt)s AND e.changed_at <= %(to_dt)s
)
SELECT grp, column_id, work_package_id FROM new_hits
UNION ALL
SELECT grp, column_id, work_package_id FROM status_hits
"""

_STATUS_STATS_HITS_CREATED_TAIL = """
SELECT
    rt.grp,
    COALESCE(m.column_id, 'new') AS column_id,
    rt.work_package_id
FROM report_tasks rt
LEFT JOIN nsi.manager_status_column m
    ON m.status_name = rt.status_name AND m.source_kind = 'status'
WHERE rt.created_at >= %(from_dt)s AND rt.created_at <= %(to_dt)s
"""

_STATUS_STATS_HITS_STATUS_CHANGED_TAIL = """,
new_hits AS (
    SELECT grp, 'new'::TEXT AS column_id, work_package_id
    FROM report_tasks
    WHERE created_at >= %(from_dt)s AND created_at <= %(to_dt)s
),
status_hits AS (
    SELECT DISTINCT
        rt.grp,
        m.column_id,
        e.work_package_id
    FROM report.status_event e
    JOIN report_tasks rt ON rt.work_package_id = e.work_package_id
    JOIN nsi.manager_status_column m
        ON m.status_name = e.to_status AND m.source_kind = 'status'
    WHERE e.changed_at >= %(from_dt)s AND e.changed_at <= %(to_dt)s
)
SELECT grp, column_id, work_package_id FROM new_hits
UNION ALL
SELECT grp, column_id, work_package_id FROM status_hits
"""


def _report_tasks_cte(group_field: str) -> str:
    group_col = _STATUS_STATS_GROUP_COL.get(group_field, "project_name")
    devops_type = TYPE_DEVOPS_REQUEST.replace("'", "''")

    if group_field == "project_team":
        standard_predicate = sql_in_report_predicate(include_devops_for_team=True)
        standard_join = sql_join_wp_type_rule(left_join=True)
    elif group_field == "author":
        standard_predicate = sql_in_report_predicate(include_devops=True)
        standard_join = sql_join_wp_type_rule(left_join=True)
    else:
        standard_predicate = "w.in_report = TRUE"
        standard_join = sql_join_wp_type_rule(left_join=True)

    where_sql = f"""
        (
            (%(type_filter)s = '{devops_type}' AND t.type_name = '{devops_type}')
            OR (
                (%(type_filter)s IS NULL OR t.type_name = %(type_filter)s)
                AND ({standard_predicate})
                AND (%(type_filter)s IS NULL OR %(type_filter)s <> '{devops_type}')
            )
        )
    """

    return f"""
WITH report_tasks AS (
    SELECT
        t.work_package_id,
        COALESCE(NULLIF(t.{group_col}, ''), '—') AS grp,
        t.created_at,
        t.status_name
    FROM report.task t
    {standard_join}
    WHERE {where_sql}
)
"""


def _status_stats_hits_sql(group_field: str, mode: str | None) -> str:
    cte = _report_tasks_cte(group_field)
    if mode == "created":
        return cte + _STATUS_STATS_HITS_CREATED_TAIL
    if mode == "status_changed":
        return cte + _STATUS_STATS_HITS_STATUS_CHANGED_TAIL
    return cte + _STATUS_STATS_HITS_TAIL


def fetch_status_stats_by_field(
    conn,
    rules: ReportRules,
    group_field: str,
    from_dt: datetime,
    to_dt: datetime,
    *,
    type_filter: str | None = None,
    mode: str | None = None,
) -> list[dict[str, Any]]:
    """Матрица статусов для одного измерения и опционального типа задачи."""
    column_ids = [column["id"] for column in rules.manager_status_columns]
    sql = _status_stats_hits_sql(group_field, mode)
    params: dict[str, Any] = {
        "from_dt": from_dt,
        "to_dt": to_dt,
        "type_filter": type_filter,
    }
    with conn.cursor() as cur:
        cur.execute(sql, params)
        hits = cur.fetchall()
    return assemble_status_stats_rows(
        hits,
        column_ids,
        sort_by_name=group_field == "author",
    )


def fetch_status_stats_all_types(
    conn,
    rules: ReportRules,
    group_field: str,
    from_dt: datetime,
    to_dt: datetime,
    *,
    mode: str | None = None,
) -> dict[str, list[dict[str, Any]]]:
    """Матрицы статусов для всех вкладок типов задач."""
    return {
        tab_id: fetch_status_stats_by_field(
            conn,
            rules,
            group_field,
            from_dt,
            to_dt,
            type_filter=task_type,
            mode=mode,
        )
        for tab_id, task_type in SUMMARY_TYPE_TABS
    }


def fetch_status_stats_bundle(
    conn,
    from_dt: datetime,
    to_dt: datetime,
    *,
    group: str | None = None,
    mode: str | None = None,
) -> dict[str, Any]:
    """
    GET /api/report/summary?section=projects|teams|authors.

    Возвращает from, to, mode и by_project | by_project_team | by_author.
    """
    rules = ReportRules.load(conn)
    result: dict[str, Any] = {
        "from": from_dt.isoformat(),
        "to": to_dt.isoformat(),
        "mode": mode,
    }
    groups = [group] if group in _STATUS_STATS_GROUP_KEYS else list(_STATUS_STATS_GROUP_KEYS)
    for field in groups:
        result[_STATUS_STATS_GROUP_KEYS[field]] = fetch_status_stats_all_types(
            conn,
            rules,
            field,
            from_dt,
            to_dt,
            mode=mode,
        )
    return result
