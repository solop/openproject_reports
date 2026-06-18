# -*- coding: utf-8 -*-
"""API-блок «Отчёты руководителя»."""

from __future__ import annotations

from report.repository.manager import fetch_manager_report
from report.services.base import ReportServiceBase


class ManagerReportService(ReportServiceBase):
    VALID_PERIODS = frozenset({"week", "month", "month-current", "month-prev"})

    def get_report(self, period: str) -> dict:
        period = (period or "week").strip()
        if period not in self.VALID_PERIODS:
            raise ValueError(f"Неизвестный period: {period}")
        with self.connection() as conn:
            return fetch_manager_report(conn, period)
