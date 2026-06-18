# -*- coding: utf-8 -*-
"""Доменные сервисы API отчёта GVC (по блокам меню)."""

from report.services.common_service import CommonReportService
from report.services.completed_work_service import CompletedWorkReportService
from report.services.gaps_service import GapsReportService
from report.services.manager_service import ManagerReportService
from report.services.project_teams_service import ProjectTeamsService
from report.services.ratings_service import RatingsReportService
from report.services.regressions_service import RegressionsReportService
from report.services.risks_service import RisksReportService
from report.services.summary_service import SummaryReportService

__all__ = [
    "CommonReportService",
    "CompletedWorkReportService",
    "GapsReportService",
    "ManagerReportService",
    "ProjectTeamsService",
    "RatingsReportService",
    "RegressionsReportService",
    "RisksReportService",
    "SummaryReportService",
]
