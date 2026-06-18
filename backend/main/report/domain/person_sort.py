# -*- coding: utf-8 -*-
"""Сортировка ФИО: по фамилии (последнее слово), затем по полному имени."""

from __future__ import annotations


def person_sort_key(name: str) -> tuple[str, str]:
    parts = name.strip().split()
    surname = parts[-1] if parts else name
    return (surname.casefold(), name.casefold())
