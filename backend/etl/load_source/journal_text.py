# -*- coding: utf-8 -*-
"""Общие функции разбора текста журнала OpenProject (HTML и plain)."""

from __future__ import annotations

import re
from typing import Optional


def strip_html(text: str) -> str:
    """Удаляет HTML-теги из фрагмента журнала."""
    return re.sub(r"<[^>]+>", "", text).strip()


def parse_field_change_from_html(text: str) -> tuple[Optional[str], Optional[str], Optional[str]]:
    """
    Парсит журнал OpenProject в HTML: значения полей в <i>...</i>.
    Возвращает (имя_поля, from_value, to_value).
    """
    if "<i>" not in text:
        return None, None, None

    m = re.search(
        r"<strong>\s*(.+?)\s*</strong>\s+присвоено\s+значение\s+<i>(.*?)</i>",
        text,
        re.IGNORECASE | re.DOTALL,
    )
    if m:
        return strip_html(m.group(1)).strip(), None, strip_html(m.group(2)).strip()

    m = re.search(
        r"<strong>\s*(.+?)\s*</strong>\s+измен[её]н[оа]?\s+с\s+<i>(.*?)</i>\s+на\s+<i>(.*?)</i>",
        text,
        re.IGNORECASE | re.DOTALL,
    )
    if m:
        return (
            strip_html(m.group(1)).strip(),
            strip_html(m.group(2)).strip(),
            strip_html(m.group(3)).strip(),
        )

    return None, None, None


def split_from_to_on_na(values_part: str) -> tuple[Optional[str], Optional[str]]:
    """
    Разбирает «FROM на TO» по последнему « на ».
    Нужно для статусов вроде «Установка на пром», где « на » входит в название.
    """
    marker = " на "
    idx = values_part.rfind(marker)
    if idx == -1:
        return None, None
    return values_part[:idx].strip(), values_part[idx + len(marker) :].strip()
