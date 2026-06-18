# -*- coding: utf-8 -*-
"""API-блок «Сводка»."""

from __future__ import annotations

from report.repository.executors import fetch_executors_by_project
from report.repository.status_stats import fetch_status_stats_bundle
from report.services.base import ReportServiceBase

_STATUS_STATS_SECTIONS = {
    "projects": "project",
    "teams": "project_team",
    "authors": "author",
}


class SummaryReportService(ReportServiceBase):
    def get_section(self, section: str, mode: str, from_date: str, to_date: str) -> dict:
        section = (section or "").strip()
        if section not in _STATUS_STATS_SECTIONS and section != "exec-projects":
            raise ValueError(f"Неизвестный раздел сводки: {section}")

        from_dt = self.parse_date_param(from_date, end_of_day=False)
        to_dt = self.parse_date_param(to_date, end_of_day=True)
        if not from_dt or not to_dt:
            raise ValueError("Параметры from и to обязательны")

        with self.connection() as conn:
            if section in _STATUS_STATS_SECTIONS:
                group = _STATUS_STATS_SECTIONS[section]
                bundle = fetch_status_stats_bundle(conn, from_dt, to_dt, group=group, mode=mode)
                return {"section": section, **bundle}

            payload = fetch_executors_by_project(conn, mode=mode, from_dt=from_dt, to_dt=to_dt)
            return {"section": section, **payload}
