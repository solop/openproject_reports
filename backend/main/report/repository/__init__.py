# -*- coding: utf-8 -*-
"""Repository package: SQL-доступ к PostgreSQL по предметным модулям."""

from report.repository.completed_work_executors import fetch_completed_work_by_executor
from report.repository.completed_work_projects import fetch_completed_work_projects_report
from report.repository.debt_blocked import fetch_debt_blocked
from report.repository.executors import fetch_executors_by_project
from report.repository.hierarchy import fetch_hierarchy_tree
from report.repository.manager import fetch_manager_report
from report.repository.manager_snapshot import ManagerSnapshot, fetch_manager_snapshot
from report.repository.meta import load_manifest_stats, load_report_meta
from report.repository.ratings import fetch_role_rating
from report.repository.regressions import fetch_combined_regression_summary, fetch_regression_report
from report.repository.stale import fetch_stale_report
from report.repository.status_stats import fetch_status_stats_bundle
from report.repository.unassigned import fetch_unassigned_ids, fetch_unassigned_summary
from report.repository.violations import (
    fetch_violation_ids_in_period,
    fetch_violations_report,
    fetch_violations_summary,
)

__all__ = [
    "ManagerSnapshot",
    "fetch_combined_regression_summary",
    "fetch_completed_work_by_executor",
    "fetch_completed_work_projects_report",
    "fetch_debt_blocked",
    "fetch_executors_by_project",
    "fetch_hierarchy_tree",
    "fetch_manager_report",
    "fetch_manager_snapshot",
    "fetch_regression_report",
    "fetch_role_rating",
    "fetch_stale_report",
    "fetch_status_stats_bundle",
    "fetch_unassigned_ids",
    "fetch_unassigned_summary",
    "fetch_violation_ids_in_period",
    "fetch_violations_report",
    "fetch_violations_summary",
    "load_manifest_stats",
    "load_report_meta",
]
