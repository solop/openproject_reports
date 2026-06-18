# -*- coding: utf-8 -*-
"""API-сервис справочника проектных команд."""

from __future__ import annotations

from report.repository.project_teams import load_project_teams, save_project_teams
from report.services.base import ReportServiceBase


class ProjectTeamsService(ReportServiceBase):
    def get_teams(self) -> dict:
        with self.connection() as conn:
            return load_project_teams(conn)

    def save_teams(self, data: dict) -> dict:
        with self.connection() as conn:
            try:
                save_project_teams(conn, data)
                conn.commit()
                return {"ok": True}
            except Exception:
                conn.rollback()
                raise
