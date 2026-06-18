# -*- coding: utf-8 -*-
"""SQL-репозиторий рейтингов исполнителей."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from report.repository.task_filters import fetch_filter_summary, load_task_ids_in_period
from report.rules import ReportRules

_VALID_ROLES = frozenset({"tech", "dev", "test"})
_ROLE_MAP = {
    "tech": ("rating_technologist", "technologist_name", True),
    "dev": ("rating_developer", "developer_name", False),
    "test": ("rating_tester", "tester_name", True),
}

_NEW_PLANNED_STATUSES = (
    "Новая",
    "Требования определены",
    "Подготовка требований",
    "Запланирована к реализации",
)

SQL_ROLE_RATING = """
WITH period_tasks AS (
    SELECT
        t.work_package_id,
        t.status_name,
        COALESCE(t.progress, 0)::INTEGER AS progress,
        t.developer_name,
        t.technologist_name,
        t.tester_name
    FROM report.task t
    JOIN nsi.wp_type_rule w ON w.type_name = t.type_name AND w.in_report = TRUE
    WHERE t.work_package_id = ANY(%s)
),
assignments AS (
    {assignments_sql}
),
stats AS (
    SELECT
        person,
        COUNT(*)::INTEGER AS total,
        COUNT(*) FILTER (WHERE status_name = ANY(%s))::INTEGER AS completed,
        COUNT(*) FILTER (WHERE status_name = ANY(%s))::INTEGER AS in_progress,
        COUNT(*) FILTER (WHERE status_name = ANY(%s))::INTEGER AS new_or_planned,
        COUNT(*) FILTER (
            WHERE status_name LIKE '%%Заблокирована%%'
               OR status_name LIKE '%%Приостановлена%%'
        )::INTEGER AS blocked,
        COALESCE(SUM(progress), 0)::INTEGER AS progress_sum,
        array_agg(DISTINCT work_package_id ORDER BY work_package_id) AS task_ids
    FROM assignments
    GROUP BY person
)
SELECT
    person,
    total,
    completed,
    in_progress,
    new_or_planned,
    blocked,
    ROUND(progress_sum::NUMERIC / NULLIF(total, 0), 1) AS avg_progress,
    ROUND(100.0 * completed / NULLIF(total, 0), 1) AS completion_rate,
    ROUND(
        completed * 10.0
        + ROUND(100.0 * completed / NULLIF(total, 0), 1) * 0.35
        + ROUND(progress_sum::NUMERIC / NULLIF(total, 0), 1) * 0.25
        + LEAST(total, 20) * 0.75,
        1
    ) AS score,
    task_ids
FROM stats
ORDER BY score DESC, completed DESC, total DESC, person
"""


def _assignments_sql(role_col: str, *, split_multi: bool) -> str:
    if split_multi:
        return f"""
    SELECT
        a.work_package_id,
        trim(part) AS person,
        a.status_name,
        a.progress
    FROM period_tasks a,
         unnest(string_to_array(a.{role_col}, ',')) AS part
    WHERE a.{role_col} NOT IN ('', '—')
      AND trim(part) <> ''
        """
    return f"""
    SELECT
        work_package_id,
        {role_col} AS person,
        status_name,
        progress
    FROM period_tasks
    WHERE {role_col} NOT IN ('', '—')
    """


def _fetch_rating_rows(
    conn,
    *,
    role_col: str,
    split_multi: bool,
    period_ids: set[int],
    completed_statuses: list[str],
    in_progress_statuses: list[str],
) -> list[dict[str, Any]]:
    if not period_ids:
        return []
    sql = SQL_ROLE_RATING.format(assignments_sql=_assignments_sql(role_col, split_multi=split_multi))
    params = (
        list(period_ids),
        list(completed_statuses),
        list(in_progress_statuses),
        list(_NEW_PLANNED_STATUSES),
    )
    with conn.cursor() as cur:
        cur.execute(sql, params)
        rows = cur.fetchall()
    result: list[dict[str, Any]] = []
    for index, row in enumerate(rows, 1):
        person, total, completed, in_progress, new_or_planned, blocked, avg_progress, completion_rate, score, task_ids = row
        result.append(
            {
                "rank": index,
                "name": person,
                "total": int(total),
                "completed": int(completed),
                "in_progress": int(in_progress),
                "new_or_planned": int(new_or_planned),
                "blocked": int(blocked),
                "avg_progress": float(avg_progress) if avg_progress is not None else 0.0,
                "completion_rate": float(completion_rate) if completion_rate is not None else 0.0,
                "score": float(score) if score is not None else 0.0,
                "task_ids": [int(task_id) for task_id in (task_ids or [])],
            }
        )
    return result


def fetch_role_rating(
    conn,
    *,
    role: str,
    mode: str,
    from_dt: datetime,
    to_dt: datetime,
) -> dict[str, Any]:
    if role not in _VALID_ROLES:
        raise ValueError(f"Неизвестная роль рейтинга: {role}")
    field_key, role_col, split_multi = _ROLE_MAP[role]
    rules = ReportRules.load(conn)
    period_ids = load_task_ids_in_period(conn, mode, from_dt, to_dt)
    rows = _fetch_rating_rows(
        conn,
        role_col=role_col,
        split_multi=split_multi,
        period_ids=period_ids,
        completed_statuses=sorted(rules.completed_statuses),
        in_progress_statuses=sorted(rules.in_progress_statuses),
    )
    return {
        "field": field_key,
        "rows": rows,
        "filter_summary": fetch_filter_summary(conn, mode, from_dt, to_dt),
    }
