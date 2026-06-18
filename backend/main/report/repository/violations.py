# -*- coding: utf-8 -*-
"""SQL-репозиторий нарушений иерархии."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from report.domain.dates import format_iso_z_optional

SQL_VIOLATIONS_ROWS = """
SELECT
    t.work_package_id,
    t.type_name,
    t.project_name,
    t.created_at,
    ls.last_changed_at
FROM report.task t
LEFT JOIN nsi.wp_type_rule w ON w.type_name = t.type_name
LEFT JOIN report.v_task_last_status ls ON ls.work_package_id = t.work_package_id
WHERE t.parent_id IS NULL
  AND COALESCE(w.parent_optional, FALSE) = FALSE
{period_filter}
ORDER BY t.work_package_id
"""

SQL_VIOLATIONS_IDS_IN_PERIOD = """
SELECT t.work_package_id
FROM report.task t
LEFT JOIN nsi.wp_type_rule w ON w.type_name = t.type_name
WHERE t.parent_id IS NULL
  AND COALESCE(w.parent_optional, FALSE) = FALSE
  AND t.created_at >= %s
  AND t.created_at <= %s
ORDER BY t.work_package_id
"""


def _period_filter_sql(
    mode: str | None,
    from_dt: datetime | None,
    to_dt: datetime | None,
) -> tuple[str, list[Any]]:
    if from_dt is None or to_dt is None:
        return "", []
    if mode == "created":
        return "AND t.created_at >= %s AND t.created_at <= %s", [from_dt, to_dt]
    return (
        "AND ("
        "(t.created_at >= %s AND t.created_at <= %s) "
        "OR (ls.last_changed_at >= %s AND ls.last_changed_at <= %s)"
        ")",
        [from_dt, to_dt, from_dt, to_dt],
    )


def _load_violation_rows(
    conn,
    *,
    mode: str | None = None,
    from_dt: datetime | None = None,
    to_dt: datetime | None = None,
) -> list[tuple[int, str, str, datetime | None, datetime | None]]:
    period_filter, params = _period_filter_sql(mode, from_dt, to_dt)
    sql = SQL_VIOLATIONS_ROWS.format(period_filter=period_filter)
    with conn.cursor() as cur:
        cur.execute(sql, params)
        return cur.fetchall()


def _aggregate_rows(rows: list[tuple]) -> dict[str, Any]:
    type_groups: dict[str, list[int]] = {}
    project_groups: dict[str, list[int]] = {}
    task_ids: list[int] = []
    items: list[dict[str, Any]] = []

    for wp_id, type_name, project_name, created_at, last_changed in rows:
        tid = int(wp_id)
        task_ids.append(tid)
        type_key = type_name or "—"
        project_key = project_name or "—"
        type_groups.setdefault(type_key, []).append(tid)
        project_groups.setdefault(project_key, []).append(tid)
        items.append(
            {
                "id": tid,
                "type": type_key,
                "project": project_key,
                "created_ts": format_iso_z_optional(created_at),
                "last_status_changed_ts": format_iso_z_optional(last_changed),
            }
        )

    def agg_rows(groups: dict[str, list[int]]) -> list[dict[str, Any]]:
        return [
            {"name": name, "count": len(ids), "task_ids": sorted(ids)}
            for name, ids in sorted(groups.items(), key=lambda pair: (-len(pair[1]), pair[0]))
        ]

    return {
        "total": len(task_ids),
        "task_ids": sorted(task_ids),
        "by_type": agg_rows(type_groups),
        "by_project": agg_rows(project_groups),
        "items": items,
    }


def fetch_violations_summary(conn) -> dict[str, Any]:
    """Полная сводка нарушений «на сейчас» для manager snapshot."""
    rows = _load_violation_rows(conn)
    payload = _aggregate_rows(rows)
    return {"missing_parent": payload}


def fetch_violations_report(
    conn,
    *,
    mode: str | None = None,
    from_dt: datetime | None = None,
    to_dt: datetime | None = None,
) -> dict[str, Any]:
    """
    Ответ GET /api/report/gaps?section=violations.

    {total, task_ids, by_type, by_project} — без items.
    """
    rows = _load_violation_rows(conn, mode=mode, from_dt=from_dt, to_dt=to_dt)
    payload = _aggregate_rows(rows)
    return {
        "total": payload["total"],
        "task_ids": payload["task_ids"],
        "by_type": payload["by_type"],
        "by_project": payload["by_project"],
    }


def export_violations_for_manager(summary: dict[str, Any]) -> dict[str, Any]:
    """Упрощённая структура violations для карточек руководителя."""
    base = summary.get("missing_parent") or {}
    return {
        "total": base.get("total", 0),
        "task_ids": base.get("task_ids", []),
        "by_type": base.get("by_type", []),
        "by_project": base.get("by_project", []),
    }


def fetch_violation_ids_in_period(
    conn,
    from_dt: datetime,
    to_dt: datetime,
) -> list[int]:
    """Id задач-нарушений, созданных в периоде (карточки руководителя)."""
    with conn.cursor() as cur:
        cur.execute(SQL_VIOLATIONS_IDS_IN_PERIOD, (from_dt, to_dt))
        return [int(row[0]) for row in cur.fetchall()]
