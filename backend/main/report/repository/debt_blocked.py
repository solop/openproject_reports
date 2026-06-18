# -*- coding: utf-8 -*-
"""SQL-репозиторий тех. долга / стоп."""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any

from report.repository.sql.assembly import debt_blocked_from_rows

SQL_DEBT_BLOCKED_ROWS = """
SELECT t.work_package_id, t.status_name, t.project_name
FROM report.task t
WHERE t.status_name = ANY(%s)
{created_filter}
ORDER BY t.project_name, t.work_package_id
"""


def fetch_debt_blocked(
    conn,
    rules,
    ref: datetime,
    *,
    days: int | None = None,
    created_from: datetime | None = None,
    created_to: datetime | None = None,
) -> dict[str, Any]:
    params: list[Any] = [list(rules.debt_blocked_statuses)]
    created_filter = ""
    if created_from is not None and created_to is not None:
        created_filter = "AND t.created_at >= %s AND t.created_at <= %s"
        params.extend([created_from, created_to])
    elif days is not None:
        from_dt = datetime(ref.year, ref.month, ref.day) - timedelta(days=days)
        created_filter = "AND t.created_at >= %s AND t.created_at <= %s"
        params.extend([from_dt, ref])
    sql = SQL_DEBT_BLOCKED_ROWS.format(created_filter=created_filter)
    with conn.cursor() as cur:
        cur.execute(sql, params)
        rows = cur.fetchall()
    return debt_blocked_from_rows(rows)
