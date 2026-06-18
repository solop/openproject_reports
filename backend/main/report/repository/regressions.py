# -*- coding: utf-8 -*-
"""SQL-репозиторий регрессий статусов."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from report.domain.dates import format_iso_z_optional, format_ru_datetime
from report.repository.task_filters import fetch_filter_summary_for_ids

TECH_REGRESSION_FROM = frozenset(
    {
        "Требования определены",
        "Запланирована к реализации",
        "В разработке",
    }
)
TECH_REGRESSION_TO = "Подготовка требований"

DEV_REGRESSION_FROM = "На проверке"
DEV_REGRESSION_TO = "В разработке"

SQL_REGRESSION_ITEMS_TECH = """
SELECT
    e.work_package_id,
    t.project_name,
    t.subject,
    t.type_name,
    trim(part) AS executor,
    e.from_status,
    e.to_status,
    e.changed_at
FROM report.status_event e
JOIN report.task t ON t.work_package_id = e.work_package_id
JOIN nsi.wp_type_rule w ON w.type_name = t.type_name AND w.in_report = TRUE
CROSS JOIN LATERAL unnest(string_to_array(t.technologist_name, ',')) AS part
WHERE e.changed_at >= %s
  AND e.changed_at <= %s
  AND e.from_status = ANY(%s)
  AND e.to_status = %s
  AND t.technologist_name NOT IN ('', '—')
  AND trim(part) <> ''
ORDER BY e.changed_at, e.work_package_id, executor
"""

SQL_REGRESSION_ITEMS_DEV = """
SELECT
    e.work_package_id,
    t.project_name,
    t.subject,
    t.type_name,
    CASE
        WHEN t.developer_name IN ('', '—') THEN '—'
        ELSE t.developer_name
    END AS executor,
    e.from_status,
    e.to_status,
    e.changed_at
FROM report.status_event e
JOIN report.task t ON t.work_package_id = e.work_package_id
JOIN nsi.wp_type_rule w ON w.type_name = t.type_name AND w.in_report = TRUE
WHERE e.changed_at >= %s
  AND e.changed_at <= %s
  AND e.from_status = %s
  AND e.to_status = %s
ORDER BY e.changed_at, e.work_package_id, executor
"""


def _rows_to_items(rows: list[tuple]) -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = []
    for wp_id, project, subject, type_name, executor, from_status, to_status, changed_at in rows:
        changed_display = format_ru_datetime(changed_at) if changed_at else "—"
        changed_iso = format_iso_z_optional(changed_at) if isinstance(changed_at, datetime) else None
        items.append(
            {
                "id": int(wp_id),
                "project": project or "—",
                "subject": subject or "—",
                "type": type_name or "—",
                "executor": executor or "—",
                "from_status": from_status or "—",
                "to_status": to_status or "—",
                "changed_at": changed_display,
                "changed_at_iso": changed_iso,
            }
        )
    return items


def _aggregate_items(items: list[dict[str, Any]], field: str) -> list[dict[str, Any]]:
    groups: dict[str, dict[str, Any]] = {}
    for item in items:
        key = item.get(field) or "—"
        bucket = groups.setdefault(key, {"count": 0, "task_ids": set()})
        bucket["count"] += 1
        bucket["task_ids"].add(int(item["id"]))
    return [
        {
            "name": name,
            "count": data["count"],
            "task_ids": sorted(data["task_ids"]),
        }
        for name, data in sorted(groups.items(), key=lambda pair: (-pair[1]["count"], pair[0]))
    ]


def _fetch_regression_items(
    conn,
    *,
    role: str,
    from_dt: datetime,
    to_dt: datetime,
) -> list[dict[str, Any]]:
    with conn.cursor() as cur:
        if role == "tech":
            cur.execute(
                SQL_REGRESSION_ITEMS_TECH,
                (from_dt, to_dt, list(TECH_REGRESSION_FROM), TECH_REGRESSION_TO),
            )
        elif role == "dev":
            cur.execute(
                SQL_REGRESSION_ITEMS_DEV,
                (from_dt, to_dt, DEV_REGRESSION_FROM, DEV_REGRESSION_TO),
            )
        else:
            raise ValueError(f"Неизвестная роль регрессий: {role}")
        rows = cur.fetchall()
    return _rows_to_items(rows)


def _build_role_report(items: list[dict[str, Any]], role: str) -> dict[str, Any]:
    if role == "tech":
        rule_label = (
            "«Требования определены», «Запланирована к реализации» или «В разработке» "
            f"→ «{TECH_REGRESSION_TO}»"
        )
    else:
        rule_label = f"«{DEV_REGRESSION_FROM}» → «{DEV_REGRESSION_TO}»"
    task_ids = sorted({int(item["id"]) for item in items})
    return {
        "role": role,
        "rule": rule_label,
        "total": len(items),
        "task_ids": task_ids,
        "by_executor": _aggregate_items(items, "executor"),
        "by_project": _aggregate_items(items, "project"),
        "items": items,
    }


def fetch_regression_report(
    conn,
    *,
    role: str,
    from_dt: datetime,
    to_dt: datetime,
) -> dict[str, Any]:
    items = _fetch_regression_items(conn, role=role, from_dt=from_dt, to_dt=to_dt)
    report = _build_role_report(items, role)
    return {
        "report": report,
        "filter_summary": fetch_filter_summary_for_ids(conn, set(report["task_ids"])),
    }


def fetch_combined_regression_summary(
    conn,
    *,
    from_dt: datetime,
    to_dt: datetime,
) -> dict[str, Any]:
    tech_items = _fetch_regression_items(conn, role="tech", from_dt=from_dt, to_dt=to_dt)
    dev_items = _fetch_regression_items(conn, role="dev", from_dt=from_dt, to_dt=to_dt)
    tech = _build_role_report(tech_items, "tech")
    dev = _build_role_report(dev_items, "dev")
    task_ids = sorted(set(tech["task_ids"]) | set(dev["task_ids"]))
    return {
        "regressions": len(task_ids),
        "regressions_ids": task_ids,
        "tech": tech,
        "dev": dev,
    }
