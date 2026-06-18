# -*- coding: utf-8 -*-
"""Снимок метрик отчёта руководителя, не зависящих от периода таблицы."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Any

from report.repository.debt_blocked import fetch_debt_blocked
from report.repository.stale import fetch_stale_by_field, fetch_stale_rows
from report.repository.unassigned import fetch_unassigned_ids
from report.repository.violations import export_violations_for_manager, fetch_violations_summary
from report.rules import ReportRules


@dataclass(frozen=True)
class ManagerSnapshot:
    no_developer_ids: list[int]
    no_technologist_ids: list[int]
    no_tester_ids: list[int]
    debt_blocked: dict[str, Any]
    violations: dict[str, Any]
    stale_by_project_2w: dict[str, dict[str, Any]]
    stale_by_project_1m: dict[str, dict[str, Any]]


def fetch_manager_snapshot(conn, rules: ReportRules, ref: datetime) -> ManagerSnapshot:
    violations_data = fetch_violations_summary(conn)
    stale_14_rows = fetch_stale_rows(conn, rules, "project", 14, ref)
    stale_30_rows = fetch_stale_rows(conn, rules, "project", 30, ref)
    return ManagerSnapshot(
        no_developer_ids=fetch_unassigned_ids(conn, rules, section="no-dev"),
        no_technologist_ids=fetch_unassigned_ids(conn, rules, section="no-tech"),
        no_tester_ids=fetch_unassigned_ids(conn, rules, section="no-test"),
        debt_blocked=fetch_debt_blocked(conn, rules, ref, days=None),
        violations=export_violations_for_manager(violations_data),
        stale_by_project_2w=fetch_stale_by_field(stale_14_rows),
        stale_by_project_1m=fetch_stale_by_field(stale_30_rows),
    )
