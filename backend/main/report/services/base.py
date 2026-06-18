# -*- coding: utf-8 -*-
"""Общая инфраструктура сервисов отчёта."""

from __future__ import annotations

from contextlib import contextmanager
from typing import Iterator

from db.config import database_url
from db.pg import connect
from report.domain.dates import parse_date_param


class ReportServiceBase:
    """Базовый класс: подключение к PostgreSQL и разбор query-параметров дат."""

    parse_date_param = staticmethod(parse_date_param)

    @contextmanager
    def connection(self) -> Iterator:
        conn = connect(database_url())
        try:
            yield conn
        finally:
            conn.close()
