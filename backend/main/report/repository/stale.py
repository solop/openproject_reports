# -*- coding: utf-8 -*-
"""SQL-репозиторий задач без смены статуса (stale)."""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any

from report.domain.dates import format_ru_datetime
from report.repository.sql.assembly import cross_tab_status_projects

SQL_STALE_ROWS = """
SELECT t.work_package_id, t.status_name, t.project_name, t.{group_field}
FROM report.task t
JOIN report.v_task_last_status ls ON ls.work_package_id = t.work_package_id
WHERE t.created_at >= %s
  AND t.status_name <> 'Выполнена'
  AND ls.last_changed_at >= %s
  AND ls.last_changed_at < %s
ORDER BY t.{group_field}, t.work_package_id
"""


def fetch_stale_rows(
    conn,
    rules,
    group_field: str,
    stale_days: int,
    ref: datetime,
) -> list[tuple]:
    scope_from = ref - timedelta(days=rules.stale_scope_days)
    cutoff = ref - timedelta(days=stale_days)
    col = {"project": "project_name", "status": "status_name"}.get(group_field, "project_name")
    sql = SQL_STALE_ROWS.format(group_field=col)
    params = [rules.metrics_min_created, scope_from, cutoff]
    with conn.cursor() as cur:
        cur.execute(sql, params)
        return cur.fetchall()


def fetch_stale_by_field(rows: list[tuple], *, value_idx: int = 3) -> dict[str, dict[str, Any]]:
    groups: dict[str, dict[str, Any]] = {}
    for row in rows:
        key = row[value_idx] or "—"
        groups.setdefault(key, {"count": 0, "task_ids": []})
        groups[key]["count"] += 1
        groups[key]["task_ids"].append(int(row[0]))
    for group in groups.values():
        group["task_ids"].sort()
    return groups


def fetch_stale_report(
    conn,
    rules,
    stale_days: int,
    ref: datetime | None = None,
    *,
    group_by: str = "project",
) -> dict[str, Any]:
    ref = ref or datetime.now()
    rows = fetch_stale_rows(conn, rules, group_by, stale_days, ref)
    scope_from = ref - timedelta(days=rules.stale_scope_days)
    cutoff = ref - timedelta(days=stale_days)
    stale_ids = sorted({int(row[0]) for row in rows})
    cross_rows = [(row[0], row[1], row[2]) for row in rows]
    return {
        "total": len(stale_ids),
        "days": stale_days,
        "scope_days": rules.stale_scope_days,
        "cutoff_date": format_ru_datetime(cutoff),
        "scope_from_date": format_ru_datetime(scope_from),
        "reference_date": format_ru_datetime(ref),
        "date_basis": "last_status_change",
        "by_status_projects": cross_tab_status_projects(cross_rows),
        "task_ids": stale_ids,
    }
