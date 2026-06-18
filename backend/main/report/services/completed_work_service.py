# -*- coding: utf-8 -*-
"""API «Выполненные работы» — отчёты по исполнителям и по проектам."""

from __future__ import annotations

from report.repository.completed_work_executors import fetch_completed_work_by_executor
from report.repository.completed_work_projects import fetch_completed_work_projects_report
from report.services.base import ReportServiceBase


class CompletedWorkReportService(ReportServiceBase):
    def get_projects_report(self) -> dict:
        with self.connection() as conn:
            return fetch_completed_work_projects_report(conn)

    def get_executors_report(self, mode: str, from_date: str, to_date: str) -> dict:
        from_dt = self.parse_date_param(from_date, end_of_day=False)
        to_dt = self.parse_date_param(to_date, end_of_day=True)
        if from_dt is None or to_dt is None:
            raise ValueError("Параметры from и to обязательны")
        with self.connection() as conn:
            return fetch_completed_work_by_executor(conn, mode=mode, from_dt=from_dt, to_dt=to_dt)
