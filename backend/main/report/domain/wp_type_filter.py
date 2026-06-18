# -*- coding: utf-8 -*-
"""Условия отбора типов задач для аналитики (in_report и исключения)."""

from __future__ import annotations

from report.rules import DEVOPS_PROJECT_TEAM, TYPE_DEVOPS_REQUEST


def sql_join_wp_type_rule(*, left_join: bool = False) -> str:
    if left_join:
        return "LEFT JOIN nsi.wp_type_rule w ON w.type_name = t.type_name"
    return "JOIN nsi.wp_type_rule w ON w.type_name = t.type_name AND w.in_report = TRUE"


def sql_in_report_predicate(
    *,
    include_devops: bool = False,
    include_devops_for_team: bool = False,
) -> str:
    devops_type = TYPE_DEVOPS_REQUEST.replace("'", "''")
    devops_team = DEVOPS_PROJECT_TEAM.replace("'", "''")
    if include_devops_for_team:
        return (
            f"(w.in_report = TRUE OR "
            f"(t.type_name = '{devops_type}' AND t.project_team = '{devops_team}'))"
        )
    if include_devops:
        return f"(w.in_report = TRUE OR t.type_name = '{devops_type}')"
    return "w.in_report = TRUE"
