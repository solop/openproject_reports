# -*- coding: utf-8 -*-
"""Тексты справки: детальная методика формирования каждого раздела отчёта."""

from __future__ import annotations

from typing import Any

from report.rules import (
    DEVOPS_PROJECT_TEAM,
    METRICS_MIN_CREATED_DISPLAY,
    PARENT_OPTIONAL_TYPES,
    REPORT_WORK_PACKAGE_TYPES,
    STALE_SCOPE_DAYS,
    STRUCTURE_TASK_TYPES,
    TYPE_DEVOPS_REQUEST,
    TYPE_FUNCTIONAL_TASK,
)


def _format_quoted_list(items) -> str:
    return ", ".join(f"«{item}»" for item in sorted(items))


def _rules_context() -> dict[str, Any]:
    from report.repository.rules import get_cached_report_rules

    rules = get_cached_report_rules()
    structure_types = rules.structure_task_types or STRUCTURE_TASK_TYPES
    not_in_report = sorted(
        set(structure_types)
        | {t for t in ("Запрос DevOps",) if t not in REPORT_WORK_PACKAGE_TYPES}
    )
    manager_cols = rules.manager_status_columns or []
    status_cols = [
        f"«{col['label']}» ({col['short']})"
        for col in manager_cols
        if col.get("source") == "status"
    ]
    new_col = next((col for col in manager_cols if col.get("source") == "created"), None)
    return {
        "rules": rules,
        "report_types": _format_quoted_list(REPORT_WORK_PACKAGE_TYPES),
        "structure_types": _format_quoted_list(structure_types),
        "parent_optional": _format_quoted_list(PARENT_OPTIONAL_TYPES),
        "not_in_analytics": _format_quoted_list(not_in_report) if not_in_report else "—",
        "no_dev": _format_quoted_list(rules.no_dev_statuses),
        "no_tech": _format_quoted_list(rules.no_tech_statuses),
        "no_test": _format_quoted_list(rules.no_test_statuses),
        "debt_blocked": _format_quoted_list(rules.debt_blocked_statuses),
        "completed": _format_quoted_list(rules.completed_statuses),
        "in_progress": _format_quoted_list(rules.in_progress_statuses),
        "excluded_projects": _format_quoted_list(rules.no_tech_excluded_projects),
        "excluded_teams": _format_quoted_list(rules.no_tech_excluded_project_teams),
        "new_col": new_col["label"] if new_col else "Новая",
        "status_cols": "; ".join(status_cols),
        "manager_cols_count": len(manager_cols),
    }


def build_help_sections() -> list[dict]:
    ctx = _rules_context()
    rules = ctx["rules"]

    filtered_note = (
        "Применяется фильтр периода в шапке: режим «Создано» — по created_at задачи; "
        "«Последняя смена статуса» — по last_changed_at (дата последнего status_event). "
        "Интервал «с»–«по» включительно (границы календарного дня)."
    )
    no_filter_note = (
        f"Фильтр периода в шапке не применяется. "
        f"Порог metrics_min_created ({METRICS_MIN_CREATED_DISPLAY}) используется только там, "
        f"где явно указано ниже."
    )
    in_report_note = (
        f"В аналитику попадают только типы in_report: {ctx['report_types']}. "
        f"Не учитываются: {ctx['not_in_analytics']} и прочие типы без флага in_report."
    )
    matrix_mode_created = (
        f"Режим «Создано»: в строку попадают задачи с created_at в периоде; "
        f"значение колонки = текущий status_name (если статус не в справочнике колонок — колонка «{ctx['new_col']}»)."
    )
    matrix_mode_changed = (
        "Режим «Смена статуса»: колонка «Новая» — задачи, созданные в периоде; "
        "остальные колонки — уникальные переходы status_event с changed_at в периоде, "
        "где to_status совпадает с именем колонки. Одна задача может быть в нескольких колонках."
    )
    matrix_columns = (
        f"Колонки матрицы ({ctx['manager_cols_count']} шт.): «{ctx['new_col']}» (source=created); "
        f"статусные: {ctx['status_cols']}. "
        "Итого по строке (total) — сумма по колонкам, возможен двойной учёт одной задачи."
    )
    matrix_tabs = (
        "Вкладки типов: «Все» — in_report (+ «Запрос DevOps» для авторов и команды «Архитектура, DevOps»); "
        "«Функц. задачи» — «Функц. задача»; «Задачи» — «Задача»; «Ошибки» — «Ошибка»; "
        f"«Запросы DevOps» — только «{TYPE_DEVOPS_REQUEST}». metrics_min_created для матрицы не применяется."
    )

    exec_buckets = [
        "Колонка «Запл.» (planned) — задачи в начальной фазе роли; «В раб.» (in_progress) — в активной работе; "
        "«Вып.» (done) — выполненная работа по правилам истории (см. ниже). Задача учитывается не более чем в одной "
        "корзине на роль; иначе не попадает в таблицу.",
        "Технолог — Запл.: текущий статус «Новая». В раб.: «Подготовка требований». "
        "Вып.: в status_event был переход в «Требования определены» и сейчас статус ≠ «Подготовка требований».",
        "Разработчик — Запл.: «Запланирована к реализации». В раб.: «В разработке». "
        "Вып.: в истории «Разработка завершена» и текущий статус ∉ {«В разработке», «Приостановлена (разработка)»}.",
        "Тестировщик — Запл.: «Разработка завершена». В раб.: «На проверке». "
        "Вып.: в истории «Выполнена» или переход «На проверке» → «В разработке».",
    ]

    rating_metrics = [
        "«Задач» — все назначенные задачи исполнителя в периоде (in_report).",
        f"«Завершено» — status_name ∈ completed: {ctx['completed']}.",
        f"«В работе» — status_name ∈ in_progress: {ctx['in_progress']}.",
        "«% завершения» = 100 × завершено / задач (1 знак после запятой).",
        "«Ср. прогресс» — среднее поля progress по задачам (1 знак).",
        "«Рейтинг» (score) = завершено×10 + %завершения×0,35 + ср.прогресс×0,25 + min(задач, 20)×0,75.",
        "Дополнительно в SQL (не всегда в UI): «новые/запланированные» — «Новая», «Требования определены», "
        "«Подготовка требований», «Запланирована к реализации»; «заблокированные» — статус содержит "
        "«Заблокирована» или «Приостановлена».",
        "Сортировка: score ↓, завершено ↓, задач ↓, ФИО.",
    ]

    stale_window = (
        f"Окно last_changed_at: ≥ (дата отчёта − {STALE_SCOPE_DAYS} дн.) и < (дата отчёта − порог). "
        f"Задачи без status_event (нет v_task_last_status) не учитываются. "
        f"Статус «Выполнена» исключается. created_at ≥ {METRICS_MIN_CREATED_DISPLAY}."
    )

    return [
        {
            "section_id": "general",
            "title": "Общие сведения",
            "steps": [
                "Отчёт формируется в браузере по данным PostgreSQL (схемы source, nsi, report).",
                in_report_note,
                f"Структурные типы (in_structure): {ctx['structure_types']} — для «Отчёт по проектам», не для матриц сводки.",
                f"Типы без обязательного родителя (parent_optional): {ctx['parent_optional']}.",
                "Angular загружает данные через HTTP API report_server.py (порт 8765).",
                "Правила статусов, типов, колонок и исключений — схема nsi, кэш get_cached_report_rules().",
                f"Порог metrics_min_created = {METRICS_MIN_CREATED_DISPLAY}: ограничивает метрики «без роли» и «застой».",
                "История статусов — report.status_event; последняя смена — report.v_task_last_status.",
                "Пустая роль исполнителя в отчёте: значение '' или «—».",
            ],
        },
        {
            "section_id": "filter",
            "title": "Фильтр по дате",
            "steps": [
                "Режим «Создано» (mode=created): задачи с created_at в интервале «с»–«по» включительно.",
                "Режим «Последняя смена статуса» (mode=status_changed): по last_changed_at из v_task_last_status.",
                "Фильтр применяется в: матрицы projects/teams/authors, exec-projects, completed-work, violations, "
                "regressions (даты), ratings. Не применяется: отчёты руководителя, no-dev/no-tech/no-test, "
                "debt-blocked, stale, completed-work-projects, settings-teams.",
                "Матрицы статусов: при «Создано» логика колонок отличается от «Смена статуса» (см. разделы матриц).",
                "Violations при status_changed: задача попадает, если создана в периоде ИЛИ last_changed_at в периоде.",
                "Regressions: период всегда по status_event.changed_at; mode в SQL не меняет логику.",
                "filter_summary в шапке для фильтруемых разделов считается только по задачам in_report.",
            ],
        },
        {
            "section_id": "modal",
            "title": "Модальные окна и карточка задачи",
            "steps": [
                "Клик по числу задач — список; клик по ID — карточка задачи.",
                "Вкладки карточки: «Основные сведения», «Дочерние задачи», «История», «Аналитика», «JSON OpenProject».",
                "История статусов — report.status_event; полная история — report.task_activity (журнал OP).",
                "Аналитика «время в статусах» — по status_history; без истории расчёт недоступен.",
                "Для метрик с дельтой (↑/↓): модальное окно показывает задачи, вошедшие в метрику и вышедшие из неё; "
                "заголовок содержит +N вошло, −M вышло и итоговое net-изменение.",
                "При загрузке списка по ID возвращаются все запрошенные задачи, включая типы вне in_report "
                "(например «Запрос DevOps»).",
            ],
        },
        {
            "section_id": "report-week",
            "title": "Отчёт за неделю",
            "steps": [
                no_filter_note,
                "Период таблицы «Статистика по проектам»: последние 7 календарных дней до даты отчёта включительно.",
                "Карточки — крупное число «все»: snapshot на дату отчёта (текущее состояние, без фильтра по неделе).",
                "Карточки — «/неделя»: задачи, созданные в периоде недели, попавшие в соответствующую метрику.",
                f"Без разработчика: developer пуст; статус ∈ no_dev ({ctx['no_dev']}); тип ≠ «{TYPE_FUNCTIONAL_TASK}»; "
                f"created_at ≥ {METRICS_MIN_CREATED_DISPLAY}.",
                f"Без технолога: technologist пуст; статус ∈ no_tech ({ctx['no_tech']}); "
                f"проект ∉ {ctx['excluded_projects']}; команда ∉ {ctx['excluded_teams']}; "
                f"created_at ≥ {METRICS_MIN_CREATED_DISPLAY}.",
                f"Без тестировщика: tester пуст; статус ∈ no_test ({ctx['no_test']}); "
                f"created_at ≥ {METRICS_MIN_CREATED_DISPLAY}.",
                f"Тех. долг/стоп: статус ∈ debt_blocked ({ctx['debt_blocked']}); все задачи; "
                "period = созданные за неделю в этих статусах.",
                f"Нарушение иерархии: parent_id IS NULL, тип не ∈ parent_optional ({ctx['parent_optional']}); "
                "period = только созданные за неделю.",
                "Регрессия: объединение tech+dev регрессий за период недели по status_event.changed_at.",
                "Дельта ↑/↓: сравнение snapshot с состоянием 7 календарных дней назад (replay ролей, типа, родителя, статуса).",
                matrix_columns,
                matrix_mode_changed,
                f"Колонки «>2 нед.» / «>1 мес.» в таблице: застой на дату отчёта ({stale_window}).",
            ],
        },
        {
            "section_id": "report-month",
            "title": "Отчёт за месяц",
            "steps": [
                no_filter_note,
                "Два периода: текущий календарный месяц и предыдущий (отдельные вкладки).",
                "Структура как у недельного: карточки snapshot + таблица проектов + stale-колонки + регрессии.",
                "Дельты ↑/↓ на вкладке «Текущий месяц» — сравнение с состоянием на 1-е число месяца (summary_previous на from_dt); на «Предыдущий месяц» карточки метрик не показываются.",
                "Срез «(все/месяц)» в карточках текущего месяца — всего в метрике / создано за календарный месяц.",
                "Таблица статусов считается отдельно для каждой вкладки по своему from_dt/to_dt.",
                "Stale-колонки одинаковы на обеих вкладках (снимок на ref, не зависит от месяца таблицы).",
                "Правила метрик карточек — те же, что в «Отчёт за неделю» (no_dev, no_tech, no_test, debt, violations, regressions).",
            ],
        },
        {
            "section_id": "projects",
            "title": "Проекты × статусы",
            "steps": [
                filtered_note,
                in_report_note,
                "Строки — project_name (пустое → «—»).",
                matrix_columns,
                matrix_mode_created,
                matrix_mode_changed,
                matrix_tabs,
            ],
        },
        {
            "section_id": "teams",
            "title": "Проектные команды × статусы",
            "steps": [
                filtered_note,
                in_report_note,
                f"Дополнительно для команды «{DEVOPS_PROJECT_TEAM}» учитываются задачи типа «{TYPE_DEVOPS_REQUEST}» "
                "(даже при in_report = false).",
                "Строки — поле «Проектная команда» (project_team из OpenProject); пустое → «—».",
                matrix_columns,
                matrix_mode_created,
                matrix_mode_changed,
                matrix_tabs,
            ],
        },
        {
            "section_id": "authors",
            "title": "Авторы × статусы",
            "steps": [
                filtered_note,
                in_report_note,
                f"Дополнительно учитываются задачи типа «{TYPE_DEVOPS_REQUEST}» (даже при in_report = false).",
                "Строки — author_name (автор задачи); пустое → «—». Сортировка строк — по ФИО (фамилия, затем имя).",
                matrix_columns,
                matrix_mode_created,
                matrix_mode_changed,
                matrix_tabs,
            ],
        },
        {
            "section_id": "exec-projects",
            "title": "Исполнители × проекты",
            "steps": [
                filtered_note,
                in_report_note,
                f"Дополнительно учитываются задачи типа «{TYPE_DEVOPS_REQUEST}» (даже при in_report = false).",
                "Сначала отбираются task_id периода (created или status_changed), затем in_report и «Запрос DevOps».",
                "Группировка: исполнитель → проект; роли: Технолог, Разработчик, Тестировщик. Сортировка исполнителей — по ФИО.",
                "Технолог и тестировщик с несколькими ФИО через запятую — каждое ФИО отдельно; разработчик — одно поле.",
                "Задача без назначенной роли в строке не учитывается для этой роли.",
                *exec_buckets,
                matrix_tabs,
            ],
        },
        {
            "section_id": "completed-work",
            "title": "Отчет по исполнителям",
            "steps": [
                filtered_note,
                "Сборка на сервере (SQL): те же правила bucket=«Вып.», что в «Исполнители × проекты»; в таблицу — только done.",
                "GET /api/report/completed-work/executors?mode=&from=&to=.",
                in_report_note,
                f"В выборку задач API также входят «{TYPE_DEVOPS_REQUEST}» (даже при in_report = false).",
                "Вкладки: Технологи, Разработчики, Тестировщики.",
                "В таблицу попадают только задачи с bucket=done для роли (правила «Вып.» из «Исполнители × проекты»).",
                "Группировка: исполнитель → проект → список задач (subject без преобразований).",
                "Дедупликация: одна задача на пару (исполнитель, роль); total вкладки = уникальные task_id.",
                "Сортировка исполнителей: по ФИО (фамилия, затем имя).",
            ],
        },
        {
            "section_id": "completed-work-projects",
            "title": "Отчет по проектам",
            "steps": [
                "Фильтр периода в шапке не применяется.",
                f"Структурная иерархия: {ctx['structure_types']} + «Функц. задача» (in_report, но в дереве как лист структуры).",
                f"Тип «{TYPE_DEVOPS_REQUEST}» не учитывается.",
                "Базовое множество: структурные узлы со статусом ≠ «Выполнена».",
                "Видимые узлы = невыполненные + все структурные предки + все структурные потомки (потомки могут быть выполненными).",
                "Под структурным узлом — дочерние «Задача» и «Ошибка» (любой статус) с progress, start_date, due_date.",
                "Нумерация иерархическая (1, 1.1, …); task_count узла — id листьев «Задача»/«Ошибка» в поддереве.",
                "metrics_min_created не применяется.",
            ],
        },
        {
            "section_id": "no-dev",
            "title": "Без разработчика",
            "steps": [
                no_filter_note,
                f"Порог: created_at ≥ {METRICS_MIN_CREATED_DISPLAY}.",
                "Пустое поле «Разработчик»: developer_name IN ('', '—').",
                f"Статус ∈ no_dev: {ctx['no_dev']}.",
                f"Исключён тип «{TYPE_FUNCTIONAL_TASK}» (NOT type_name = 'Функц. задача').",
                "Фильтр in_report не применяется — учитываются все типы в report.task.",
                "Не учитываются задачи с заполненным разработчиком, даже если статус вне no_dev.",
                "Группировка по project_name; total — сумма по проектам.",
            ],
        },
        {
            "section_id": "no-tech",
            "title": "Без технologа",
            "steps": [
                no_filter_note,
                f"Порог: created_at ≥ {METRICS_MIN_CREATED_DISPLAY}.",
                "Пустое поле «Технолог»: technologist_name IN ('', '—').",
                f"Статус ∈ no_tech: {ctx['no_tech']}.",
                f"Исключены проекты (nsi.excluded_project): {ctx['excluded_projects'] or '—'}.",
                f"Исключены проектные команды (no_tech_excluded_project_teams): {ctx['excluded_teams']}.",
                f"Тип «{TYPE_FUNCTIONAL_TASK}» не исключается (в отличие от no-dev).",
                "Статусы вне no_tech (например «Новая», «Тех. долг») не попадают в метрику.",
                "Группировка по project_name.",
            ],
        },
        {
            "section_id": "no-test",
            "title": "Без тестировщика",
            "steps": [
                no_filter_note,
                f"Порог: created_at ≥ {METRICS_MIN_CREATED_DISPLAY}.",
                "Пустое поле «Тестировщик»: tester_name IN ('', '—').",
                f"Статус ∈ no_test: {ctx['no_test']}.",
                "Другие статусы (все кроме «На проверке» и «Выполнена») не учитываются.",
                "Исключений по проекту/команде нет.",
                "Группировка по project_name.",
            ],
        },
        {
            "section_id": "violations",
            "title": "Нарушение иерархии",
            "steps": [
                filtered_note,
                "Условие: parent_id IS NULL и wp_type_rule.parent_optional = FALSE.",
                f"Типы без нарушения (parent_optional): {ctx['parent_optional']}.",
                "Режим created: created_at в периоде.",
                "Режим status_changed: created_at в периоде OR last_changed_at в периоде.",
                "metrics_min_created не применяется.",
                "Таблицы: по типу задачи (by_type) и по проекту (by_project).",
                "В snapshot отчёта руководителя — все нарушения без фильтра периода.",
            ],
        },
        {
            "section_id": "debt-blocked",
            "title": "Тех. долг / стоп",
            "steps": [
                no_filter_note,
                f"Текущий status_name ∈ debt_blocked: {ctx['debt_blocked']}.",
                "metrics_min_created не применяется; типы in_report не фильтруются.",
                "Вкладка «Всего» — все задачи в debt_blocked статусах.",
                "Вкладки «7 / 14 / 30 дней» — дополнительно created_at ∈ [day_start(ref−N), ref] (N = 7, 14 или 30).",
                "Разбивки: by_status, by_project, кросс-таблица by_status_projects (статус × проект).",
                "Статусы вне debt_blocked (например «В разработке», «Выполнена») не попадают ни в одну вкладку.",
            ],
        },
        {
            "section_id": "stale-2w",
            "title": "Без смены статуса > 2 нед.",
            "steps": [
                no_filter_note,
                stale_window.replace("порог", "14 дней"),
                "Порог застоя: last_changed_at < (дата отчёта − 14 дней) — т.е. без смены статуса более 14 дней.",
                "Кросс-таблица: строки — статус, столбцы — проект, ячейка — число задач.",
                "В отчёте руководителя — колонка «>2 нед.» per project (тот же расчёт).",
            ],
        },
        {
            "section_id": "stale-1m",
            "title": "Без смены статуса > 1 мес.",
            "steps": [
                no_filter_note,
                stale_window.replace("порог", "30 дней"),
                "Порог застоя: last_changed_at < (дата отчёта − 30 дней) — т.е. без смены статуса более 30 дней.",
                "Кросс-таблица: статус × проект.",
                "В отчёте руководителя — колонка «>1 мес.».",
            ],
        },
        {
            "section_id": "regressions-tech",
            "title": "Регрессии по технologам",
            "steps": [
                "Период: status_event.changed_at ∈ [from, to] по датам фильтра шапки.",
                in_report_note,
                "Обратные переходы (from_status → to_status): "
                "«Требования определены» → «Подготовка требований»; "
                "«Запланирована к реализации» → «Подготовка требований»; "
                "«В разработке» → «Подготовка требований».",
                "Назначен technologist (не пуст); несколько ФИО — отдельная строка на каждое.",
                "Прямые переходы и другие пары статусов не учитываются.",
                "Группировки: by_executor (технолог), by_project; детальный список items.",
                "metrics_min_created не применяется.",
            ],
        },
        {
            "section_id": "regressions-dev",
            "title": "Регрессии по разработчикам",
            "steps": [
                "Период: status_event.changed_at ∈ [from, to].",
                in_report_note,
                "Обратный переход: «На проверке» → «В разработке» (единственная пара).",
                "Исполнитель = developer_name (может быть «—»).",
                "Группировки: by_executor, by_project.",
                "metrics_min_created не применяется.",
            ],
        },
        {
            "section_id": "rating-tech",
            "title": "Рейтинг технologов",
            "steps": [
                filtered_note,
                in_report_note,
                "Агрегация по полю «Технолог»; несколько ФИО через запятую — разбиваются.",
                *rating_metrics,
            ],
        },
        {
            "section_id": "rating-dev",
            "title": "Рейтинг разработчиков",
            "steps": [
                filtered_note,
                in_report_note,
                "Агрегация по «Разработчик» — одно значение на задачу, без split.",
                *rating_metrics,
            ],
        },
        {
            "section_id": "rating-test",
            "title": "Рейтинг тестировщиков",
            "steps": [
                filtered_note,
                in_report_note,
                "Агрегация по «Тестировщик»; несколько ФИО через запятую — разбиваются.",
                *rating_metrics,
            ],
        },
        {
            "section_id": "settings-teams",
            "title": "Проектные команды",
            "steps": [
                "Справочник PostgreSQL (nsi.project_team*), не отчёт по задачам; фильтр периода не применяется.",
                "Вкладка «Проект и роли»: матрица «проект × роль» (Технологи, Разработчики, Тестировщики) — только просмотр.",
                "Ячейка матрицы: участники, назначенные на проект; у разработчиков — группы Front/Back/DAGs/Маппинги/DevOps.",
                "Вкладка «Настройки»: редактирование команд, портфеля проектов, состава и назначений.",
                "Для разработчиков: func_roles {front, back, dag, mappings, devops} и participation {primary, involved}.",
                "Неактивные команды/участники/проекты: active=FALSE (скрыты, но сохранены).",
                f"Данные влияют на project_team в задачах и исключение команды {ctx['excluded_teams']} в метрике «Без технologа».",
                "Справочники ref_person и ref_project (active) — для выбора в UI.",
            ],
        },
    ]
