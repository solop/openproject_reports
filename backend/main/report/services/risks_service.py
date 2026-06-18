# -*- coding: utf-8 -*-
"""API-блок «Риски»."""

from __future__ import annotations

from datetime import datetime

from report.repository.debt_blocked import fetch_debt_blocked
from report.repository.stale import fetch_stale_report
from report.rules import ReportRules
from report.services.base import ReportServiceBase

_SECTION_MAP = {
    "debt-blocked": "debt_blocked",
    "stale-2w": "stale_14",
    "stale-1m": "stale_30",
}


class RisksReportService(ReportServiceBase):
    def get_section(self, section: str) -> dict:
        section = (section or "").strip()
        if section not in _SECTION_MAP:
            raise ValueError(f"Неизвестный раздел рисков: {section}")

        with self.connection() as conn:
            rules = ReportRules.load(conn)
            ref = datetime.now()
            if section == "debt-blocked":
                debt_blocked = {
                    "all": fetch_debt_blocked(conn, rules, ref, days=None),
                    "days_7": fetch_debt_blocked(conn, rules, ref, days=7),
                    "days_14": fetch_debt_blocked(conn, rules, ref, days=14),
                    "days_30": fetch_debt_blocked(conn, rules, ref, days=30),
                }
                return {"section": section, "debt_blocked": debt_blocked}
            stale_days = 14 if section == "stale-2w" else 30
            stale = fetch_stale_report(conn, rules, stale_days, ref)
            return {"section": section, "stale": stale}
