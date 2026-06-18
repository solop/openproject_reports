# -*- coding: utf-8 -*-
"""Общие ресурсы отчёта: задачи, история, модальные детали."""

from __future__ import annotations

from datetime import datetime

from report.manifest import build_manifest
from report.repository.hierarchy import fetch_hierarchy_tree
from report.repository.meta import load_manifest_stats, load_report_meta
from report.repository.tasks import (
    build_task_index,
    enrich_tasks_with_ancestors,
    enrich_tasks_with_last_status,
    load_enriched_tasks,
    load_status_history_map,
    load_task_activities_map,
    load_tasks_by_parent_id,
    load_work_package_raw,
)
from report.repository.task_filters import expand_task_ids_with_ancestors, fetch_filter_summary, load_task_ids_in_period
from report.services.base import ReportServiceBase


class CommonReportService(ReportServiceBase):
    """Manifest и вспомогательные данные для модалок и деталей задач."""

    VALID_MODES = frozenset({"created", "status_changed"})

    def _parse_period(
        self,
        mode: str,
        from_date: str,
        to_date: str,
        *,
        required: bool = False,
    ) -> tuple[str | None, datetime | None, datetime | None]:
        if not from_date or not to_date:
            if required:
                raise ValueError("Параметры from и to обязательны")
            return None, None, None
        from_dt = self.parse_date_param(from_date, end_of_day=False)
        to_dt = self.parse_date_param(to_date, end_of_day=True)
        if not from_dt or not to_dt:
            raise ValueError("Некорректные параметры from/to")
        parsed_mode = mode if mode in self.VALID_MODES else "status_changed"
        return parsed_mode, from_dt, to_dt

    @staticmethod
    def _parse_task_ids(raw: str | None) -> set[int] | None:
        if not raw:
            return None
        ids: set[int] = set()
        for part in raw.split(","):
            part = part.strip()
            if part:
                ids.add(int(part))
        return ids or None

    def get_manifest(self) -> dict:
        with self.connection() as conn:
            meta = load_report_meta(conn)
            return build_manifest(meta, load_manifest_stats(conn))

    @staticmethod
    def _tasks_by_requested_ids(bundle: dict, requested: set[int]) -> list[dict]:
        """Задачи по явному списку ids — без отсечения по типу work package."""
        return [
            task for task in bundle["all_tasks"]
            if int(task["id"]) in requested
        ]

    def get_tasks(
        self,
        mode: str = "",
        from_date: str = "",
        to_date: str = "",
        *,
        ids: str | None = None,
        parent_id: str | None = None,
    ) -> list[dict]:
        with self.connection() as conn:
            task_ids = self._parse_task_ids(ids)
            if task_ids is not None:
                requested = task_ids
                bundle = load_enriched_tasks(conn, task_ids=task_ids)
                return self._tasks_by_requested_ids(bundle, requested)
            if parent_id:
                pid = int(parent_id)
                tasks = load_tasks_by_parent_id(conn, pid)
                if not tasks:
                    return []
                child_ids = {int(t["id"]) for t in tasks}
                history_map = load_status_history_map(conn, task_ids=child_ids)
                enrich_tasks_with_last_status(tasks, history_map)
                enrich_tasks_with_ancestors(tasks, build_task_index(tasks))
                return tasks
            parsed_mode, from_dt, to_dt = self._parse_period(mode, from_date, to_date)
            bundle = load_enriched_tasks(
                conn,
                mode=parsed_mode,
                from_dt=from_dt,
                to_dt=to_dt,
            )
            return list(bundle["tasks"])

    def get_structure_tasks(
        self,
        mode: str = "",
        from_date: str = "",
        to_date: str = "",
        *,
        ids: str | None = None,
    ) -> list[dict]:
        with self.connection() as conn:
            task_ids = self._parse_task_ids(ids)
            if task_ids is not None:
                bundle = load_enriched_tasks(conn, task_ids=task_ids)
            else:
                parsed_mode, from_dt, to_dt = self._parse_period(mode, from_date, to_date)
                bundle = load_enriched_tasks(
                    conn,
                    mode=parsed_mode,
                    from_dt=from_dt,
                    to_dt=to_dt,
                )
            return list(bundle["structure_tasks"])

    def get_status_history(
        self,
        mode: str = "",
        from_date: str = "",
        to_date: str = "",
        *,
        ids: str | None = None,
    ) -> dict[str, list[dict]]:
        with self.connection() as conn:
            task_ids = self._parse_task_ids(ids)
            if task_ids is not None:
                bundle = load_enriched_tasks(conn, task_ids=task_ids)
            else:
                parsed_mode, from_dt, to_dt = self._parse_period(mode, from_date, to_date)
                bundle = load_enriched_tasks(
                    conn,
                    mode=parsed_mode,
                    from_dt=from_dt,
                    to_dt=to_dt,
                )
            return dict(bundle["status_history"])

    def get_task_activities(
        self,
        mode: str = "",
        from_date: str = "",
        to_date: str = "",
        *,
        ids: str | None = None,
    ) -> dict[str, list[dict]]:
        with self.connection() as conn:
            task_ids = self._parse_task_ids(ids)
            if task_ids is None:
                parsed_mode, from_dt, to_dt = self._parse_period(mode, from_date, to_date)
                if parsed_mode and from_dt and to_dt:
                    period_ids = load_task_ids_in_period(conn, parsed_mode, from_dt, to_dt)
                    task_ids = expand_task_ids_with_ancestors(conn, period_ids)
            return load_task_activities_map(conn, task_ids=task_ids)

    def get_hierarchy(
        self,
        mode: str = "",
        from_date: str = "",
        to_date: str = "",
        *,
        ids: str | None = None,
    ) -> dict:
        with self.connection() as conn:
            task_ids = self._parse_task_ids(ids)
            if task_ids is not None:
                return fetch_hierarchy_tree(conn, task_ids=task_ids)
            parsed_mode, from_dt, to_dt = self._parse_period(mode, from_date, to_date)
            return fetch_hierarchy_tree(
                conn,
                mode=parsed_mode,
                from_dt=from_dt,
                to_dt=to_dt,
            )

    def get_work_package_raw(self, task_id: int) -> dict:
        with self.connection() as conn:
            return load_work_package_raw(conn, task_id)

    def get_filter_summary(self, mode: str, from_date: str, to_date: str) -> dict:
        """Сводка filter_summary для шапки отчёта (SQL, без загрузки всех задач)."""
        parsed_mode, from_dt, to_dt = self._parse_period(mode, from_date, to_date, required=True)
        with self.connection() as conn:
            return fetch_filter_summary(conn, parsed_mode, from_dt, to_dt)
