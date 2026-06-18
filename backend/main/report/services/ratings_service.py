# -*- coding: utf-8 -*-
"""API-блок «Рейтинги»."""

from __future__ import annotations

from report.repository.ratings import fetch_role_rating
from report.services.base import ReportServiceBase

_VALID_ROLES = frozenset({"tech", "dev", "test"})


class RatingsReportService(ReportServiceBase):
    def get_rating(self, role: str, mode: str, from_date: str, to_date: str) -> dict:
        role = (role or "").strip()
        if role not in _VALID_ROLES:
            raise ValueError(f"Неизвестная роль рейтинга: {role}")

        from_dt = self.parse_date_param(from_date, end_of_day=False)
        to_dt = self.parse_date_param(to_date, end_of_day=True)
        if not from_dt or not to_dt:
            raise ValueError("Параметры from и to обязательны")

        with self.connection() as conn:
            payload = fetch_role_rating(conn, role=role, mode=mode, from_dt=from_dt, to_dt=to_dt)
            return {
                "section": f"rating-{role}",
                "role": role,
                "field": payload["field"],
                "rows": payload["rows"],
                "filter_summary": payload["filter_summary"],
            }
