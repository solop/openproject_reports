# -*- coding: utf-8 -*-
"""API-блок «Пробелы ведения»."""

from __future__ import annotations

from report.repository.task_filters import fetch_filter_summary
from report.repository.unassigned import fetch_unassigned_summary
from report.repository.violations import fetch_violations_report
from report.rules import ReportRules
from report.services.base import ReportServiceBase

_GAPS_SECTIONS = frozenset({"no-dev", "no-tech", "no-test", "violations"})


class GapsReportService(ReportServiceBase):
    def get_section(self, section: str, mode: str, from_date: str, to_date: str) -> dict:
        section = (section or "").strip()
        if section not in _GAPS_SECTIONS:
            raise ValueError(f"Неизвестный раздел пробелов: {section}")

        with self.connection() as conn:
            if section == "violations":
                from_dt = self.parse_date_param(from_date, end_of_day=False)
                to_dt = self.parse_date_param(to_date, end_of_day=True)
                report = fetch_violations_report(
                    conn,
                    mode=mode if from_dt and to_dt else None,
                    from_dt=from_dt,
                    to_dt=to_dt,
                )
                return {"section": section, "report": report}

            report = fetch_unassigned_summary(conn, ReportRules.load(conn), section=section)
            result: dict = {"section": section, "report": report}
            from_dt = self.parse_date_param(from_date, end_of_day=False)
            to_dt = self.parse_date_param(to_date, end_of_day=True)
            if from_dt and to_dt:
                result["filter_summary"] = fetch_filter_summary(conn, mode, from_dt, to_dt)
            return result
