# -*- coding: utf-8 -*-
"""API-блок «Регрессии статусов»."""

from __future__ import annotations

from report.repository.regressions import fetch_regression_report
from report.services.base import ReportServiceBase

_VALID_ROLES = frozenset({"tech", "dev"})


class RegressionsReportService(ReportServiceBase):
    def get_section(self, role: str, mode: str, from_date: str, to_date: str) -> dict:
        role = (role or "").strip()
        if role not in _VALID_ROLES:
            raise ValueError(f"Неизвестная роль регрессий: {role}")

        from_dt = self.parse_date_param(from_date, end_of_day=False)
        to_dt = self.parse_date_param(to_date, end_of_day=True)
        if not from_dt or not to_dt:
            raise ValueError("Параметры from и to обязательны")

        with self.connection() as conn:
            payload = fetch_regression_report(conn, role=role, from_dt=from_dt, to_dt=to_dt)
            return {
                "section": f"regressions-{role}",
                "role": role,
                "report": payload.get("report", payload),
                "filter_summary": payload.get("filter_summary", {}),
            }
