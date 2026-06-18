# -*- coding: utf-8 -*-
"""Сборка одного периода отчёта руководителя."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from report.domain.dates import format_ru_date, format_ru_datetime
from report.repository.debt_blocked import fetch_debt_blocked
from report.repository.manager_snapshot import ManagerSnapshot
from report.repository.regressions import fetch_combined_regression_summary
from report.repository.status_stats import fetch_status_stats_by_field
from report.repository.unassigned import fetch_unassigned_ids
from report.repository.violations import fetch_violation_ids_in_period
from report.rules import ReportRules


def _period_unassigned_ids(
    conn,
    rules: ReportRules,
    from_dt: datetime,
    to_dt: datetime,
) -> tuple[list[int], list[int], list[int]]:
    return (
        fetch_unassigned_ids(conn, rules, section="no-dev", created_from=from_dt, created_to=to_dt),
        fetch_unassigned_ids(conn, rules, section="no-tech", created_from=from_dt, created_to=to_dt),
        fetch_unassigned_ids(conn, rules, section="no-test", created_from=from_dt, created_to=to_dt),
    )


def build_manager_period_report(
    conn,
    snapshot: ManagerSnapshot,
    rules: ReportRules,
    ref: datetime,
    from_dt: datetime,
    to_dt: datetime,
    label: str,
) -> dict[str, Any]:
    no_dev_period_ids, no_tech_period_ids, no_test_period_ids = _period_unassigned_ids(
        conn, rules, from_dt, to_dt
    )
    debt_period = fetch_debt_blocked(
        conn,
        rules,
        ref,
        created_from=from_dt,
        created_to=to_dt,
    )
    violations_period_ids = fetch_violation_ids_in_period(conn, from_dt, to_dt)
    regression_summary = fetch_combined_regression_summary(
        conn,
        from_dt=from_dt,
        to_dt=to_dt,
    )

    return {
        "period": {
            "label": label,
            "from": from_dt.isoformat(),
            "to": to_dt.isoformat(),
            "from_display": format_ru_date(from_dt),
            "to_display": format_ru_date(to_dt),
            "reference": format_ru_datetime(ref),
        },
        "summary": {
            "no_developer": len(snapshot.no_developer_ids),
            "no_developer_ids": snapshot.no_developer_ids,
            "no_technologist": len(snapshot.no_technologist_ids),
            "no_technologist_ids": snapshot.no_technologist_ids,
            "no_tester": len(snapshot.no_tester_ids),
            "no_tester_ids": snapshot.no_tester_ids,
            "debt_blocked": snapshot.debt_blocked["total"],
            "debt_blocked_ids": snapshot.debt_blocked["task_ids"],
            "violations_hierarchy": snapshot.violations["total"],
            "violations_hierarchy_ids": sorted(snapshot.violations["task_ids"]),
            "no_developer_period": len(no_dev_period_ids),
            "no_developer_period_ids": no_dev_period_ids,
            "no_technologist_period": len(no_tech_period_ids),
            "no_technologist_period_ids": no_tech_period_ids,
            "no_tester_period": len(no_test_period_ids),
            "no_tester_period_ids": no_test_period_ids,
            "debt_blocked_period": debt_period["total"],
            "debt_blocked_period_ids": debt_period["task_ids"],
            "violations_hierarchy_period": len(violations_period_ids),
            "violations_hierarchy_period_ids": violations_period_ids,
            "regressions": regression_summary["regressions"],
            "regressions_ids": regression_summary["regressions_ids"],
        },
        "stats_by_project": fetch_status_stats_by_field(
            conn,
            rules,
            "project",
            from_dt,
            to_dt,
        ),
        "stale_by_project_2w": snapshot.stale_by_project_2w,
        "stale_by_project_1m": snapshot.stale_by_project_1m,
        "regressions": {
            "tech": regression_summary["tech"],
            "dev": regression_summary["dev"],
        },
    }
