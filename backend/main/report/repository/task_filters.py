# -*- coding: utf-8 -*-
"""Фильтрация задач по периоду и сводка filter_summary на уровне SQL."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from report.domain.wp_type_filter import sql_in_report_predicate, sql_join_wp_type_rule

SQL_TASK_IDS_IN_PERIOD_CREATED = """
SELECT work_package_id
FROM report.task
WHERE created_at >= %s
  AND created_at <= %s
"""

SQL_TASK_IDS_IN_PERIOD_STATUS_CHANGED = """
SELECT t.work_package_id
FROM report.task t
JOIN report.v_task_last_status ls ON ls.work_package_id = t.work_package_id
WHERE ls.last_changed_at >= %s
  AND ls.last_changed_at <= %s
"""

SQL_TASK_IDS_WITH_STATUS_EVENT_IN_PERIOD = """
SELECT DISTINCT work_package_id
FROM report.status_event
WHERE changed_at >= %s
  AND changed_at <= %s
"""

SQL_EXPAND_TASK_IDS_WITH_ANCESTORS = """
WITH RECURSIVE chain AS (
    SELECT work_package_id, parent_id
    FROM report.task
    WHERE work_package_id = ANY(%s)
    UNION
    SELECT t.work_package_id, t.parent_id
    FROM report.task t
    JOIN chain c ON t.work_package_id = c.parent_id
)
SELECT work_package_id FROM chain
"""


def _filtered_tasks_sql(*, include_devops: bool = False) -> str:
    if include_devops:
        join = sql_join_wp_type_rule(left_join=True)
        predicate = sql_in_report_predicate(include_devops=True)
        return f"""
    SELECT
        t.work_package_id,
        t.project_name,
        t.status_name,
        t.developer_name,
        t.technologist_name,
        t.tester_name
    FROM report.task t
    {join}
    WHERE {predicate}
      AND t.work_package_id = ANY(%s)
"""
    return """
    SELECT
        t.work_package_id,
        t.project_name,
        t.status_name,
        t.developer_name,
        t.technologist_name,
        t.tester_name
    FROM report.task t
    JOIN nsi.wp_type_rule w ON w.type_name = t.type_name AND w.in_report = TRUE
    WHERE t.work_package_id = ANY(%s)
"""


def _filter_summary_sql(*, include_devops: bool = False) -> str:
    filtered = _filtered_tasks_sql(include_devops=include_devops).strip()
    return f"""
WITH filtered AS (
    {filtered}
)
SELECT
    (SELECT COUNT(*)::INTEGER FROM filtered),
    (SELECT COUNT(DISTINCT project_name)::INTEGER FROM filtered),
    (SELECT COUNT(DISTINCT status_name)::INTEGER FROM filtered),
    (SELECT COUNT(DISTINCT developer_name)::INTEGER FROM filtered
     WHERE developer_name NOT IN ('', '—')),
    (SELECT COUNT(DISTINCT trim(part))::INTEGER
     FROM filtered,
          unnest(string_to_array(technologist_name, ',')) AS part
     WHERE technologist_name NOT IN ('', '—') AND trim(part) <> ''),
    (SELECT COUNT(DISTINCT trim(part))::INTEGER
     FROM filtered,
          unnest(string_to_array(tester_name, ',')) AS part
     WHERE tester_name NOT IN ('', '—') AND trim(part) <> ''),
    (SELECT COALESCE(array_agg(work_package_id ORDER BY work_package_id), ARRAY[]::BIGINT[]) FROM filtered)
"""


def _filter_summary_by_status_sql(*, include_devops: bool = False) -> str:
    if include_devops:
        join = sql_join_wp_type_rule(left_join=True)
        predicate = sql_in_report_predicate(include_devops=True)
        return f"""
SELECT status_name, array_agg(work_package_id ORDER BY work_package_id)
FROM report.task t
{join}
WHERE {predicate}
  AND t.work_package_id = ANY(%s)
GROUP BY status_name
ORDER BY COUNT(*) DESC, status_name
"""
    return """
SELECT status_name, array_agg(work_package_id ORDER BY work_package_id)
FROM report.task t
JOIN nsi.wp_type_rule w ON w.type_name = t.type_name AND w.in_report = TRUE
WHERE t.work_package_id = ANY(%s)
GROUP BY status_name
ORDER BY COUNT(*) DESC, status_name
"""


def _filter_summary_by_project_sql(*, include_devops: bool = False) -> str:
    if include_devops:
        join = sql_join_wp_type_rule(left_join=True)
        predicate = sql_in_report_predicate(include_devops=True)
        return f"""
SELECT project_name, array_agg(work_package_id ORDER BY work_package_id)
FROM report.task t
{join}
WHERE {predicate}
  AND t.work_package_id = ANY(%s)
GROUP BY project_name
ORDER BY COUNT(*) DESC, project_name
"""
    return """
SELECT project_name, array_agg(work_package_id ORDER BY work_package_id)
FROM report.task t
JOIN nsi.wp_type_rule w ON w.type_name = t.type_name AND w.in_report = TRUE
WHERE t.work_package_id = ANY(%s)
GROUP BY project_name
ORDER BY COUNT(*) DESC, project_name
"""


def _empty_filter_summary() -> dict[str, Any]:
    return {
        "total_tasks": 0,
        "projects_count": 0,
        "statuses_count": 0,
        "devs_count": 0,
        "techs_count": 0,
        "testers_count": 0,
        "in_filter_ids": [],
        "by_status": [],
        "by_project": [],
    }


def _rows_to_count_groups(rows: list[tuple]) -> list[dict[str, Any]]:
    return [
        {
            "name": name or "—",
            "count": len(task_ids),
            "task_ids": [int(task_id) for task_id in task_ids],
        }
        for name, task_ids in rows
    ]


def load_task_ids_in_period(
    conn,
    mode: str,
    from_dt: datetime,
    to_dt: datetime,
) -> set[int]:
    """Возвращает id задач, попавших в период по mode."""
    sql = (
        SQL_TASK_IDS_IN_PERIOD_STATUS_CHANGED
        if mode == "status_changed"
        else SQL_TASK_IDS_IN_PERIOD_CREATED
    )
    with conn.cursor() as cur:
        cur.execute(sql, (from_dt, to_dt))
        return {int(row[0]) for row in cur.fetchall()}


def load_task_ids_with_status_events_in_period(
    conn,
    from_dt: datetime,
    to_dt: datetime,
) -> set[int]:
    """Id задач с хотя бы одним событием смены статуса в периоде."""
    with conn.cursor() as cur:
        cur.execute(SQL_TASK_IDS_WITH_STATUS_EVENT_IN_PERIOD, (from_dt, to_dt))
        return {int(row[0]) for row in cur.fetchall()}


def expand_task_ids_with_ancestors(conn, task_ids: set[int]) -> set[int]:
    """Добавляет предков задач (для иерархии и карточки задачи)."""
    if not task_ids:
        return set()
    with conn.cursor() as cur:
        cur.execute(SQL_EXPAND_TASK_IDS_WITH_ANCESTORS, (list(task_ids),))
        return {int(row[0]) for row in cur.fetchall()}


def fetch_filter_summary_for_ids(
    conn,
    period_ids: set[int],
    *,
    include_devops: bool = False,
) -> dict[str, Any]:
    """Сводка filter_summary по набору id задач (SQL)."""
    if not period_ids:
        return _empty_filter_summary()
    ids = list(period_ids)
    with conn.cursor() as cur:
        cur.execute(_filter_summary_sql(include_devops=include_devops), (ids,))
        (
            total_tasks,
            projects_count,
            statuses_count,
            devs_count,
            techs_count,
            testers_count,
            in_filter_ids,
        ) = cur.fetchone()
        cur.execute(_filter_summary_by_status_sql(include_devops=include_devops), (ids,))
        by_status_rows = cur.fetchall()
        cur.execute(_filter_summary_by_project_sql(include_devops=include_devops), (ids,))
        by_project_rows = cur.fetchall()
    return {
        "total_tasks": int(total_tasks),
        "projects_count": int(projects_count),
        "statuses_count": int(statuses_count),
        "devs_count": int(devs_count),
        "techs_count": int(techs_count),
        "testers_count": int(testers_count),
        "in_filter_ids": [int(task_id) for task_id in (in_filter_ids or [])],
        "by_status": _rows_to_count_groups(by_status_rows),
        "by_project": _rows_to_count_groups(by_project_rows),
    }


def fetch_filter_summary(
    conn,
    mode: str,
    from_dt: datetime,
    to_dt: datetime,
    *,
    include_devops: bool = False,
) -> dict[str, Any]:
    """Сводка filter_summary по задачам периода (SQL)."""
    period_ids = load_task_ids_in_period(conn, mode, from_dt, to_dt)
    return fetch_filter_summary_for_ids(conn, period_ids, include_devops=include_devops)
