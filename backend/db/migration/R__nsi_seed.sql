-- Повторяемый seed правил отчёта (из prepare_data/constants.py и openproject_data.py)

-- Роли исполнителей
INSERT INTO nsi.role (code, label, sort_order) VALUES
    ('technologist', 'Технолог', 1),
    ('developer', 'Разработчик', 2),
    ('tester', 'Тестировщик', 3)
ON CONFLICT (code) DO UPDATE SET
    label = EXCLUDED.label,
    sort_order = EXCLUDED.sort_order,
    updated_at = NOW();

-- Наборы статусов
INSERT INTO nsi.status_set (code, description) VALUES
    ('completed', 'Завершённые статусы'),
    ('in_progress', 'В работе'),
    ('no_tech', 'Статусы, где ожидается технолог'),
    ('no_dev', 'Статусы, где ожидается разработчик'),
    ('no_test', 'Статусы, где ожидается тестировщик'),
    ('debt_blocked', 'Тех. долг и блокировки')
ON CONFLICT (code) DO UPDATE SET
    description = EXCLUDED.description,
    updated_at = NOW();

DELETE FROM nsi.status_set_member;

INSERT INTO nsi.status_set_member (set_code, status_name) VALUES
    ('completed', 'Выполнена'),
    ('completed', 'Разработка завершена'),
    ('in_progress', 'В разработке'),
    ('in_progress', 'На проверке'),
    ('in_progress', 'Запланирована к реализации'),
    ('no_tech', 'Подготовка требований'),
    ('no_tech', 'Требования определены'),
    ('no_tech', 'Запланирована к реализации'),
    ('no_tech', 'В разработке'),
    ('no_tech', 'Разработка завершена'),
    ('no_tech', 'Приостановлена (разработка)'),
    ('no_tech', 'Заблокирована (разработка)'),
    ('no_tech', 'На проверке'),
    ('no_tech', 'Выполнена'),
    ('no_dev', 'Запланирована к реализации'),
    ('no_dev', 'В разработке'),
    ('no_dev', 'Разработка завершена'),
    ('no_dev', 'Приостановлена (разработка)'),
    ('no_dev', 'Заблокирована (разработка)'),
    ('no_dev', 'На проверке'),
    ('no_dev', 'Выполнена'),
    ('no_test', 'На проверке'),
    ('no_test', 'Выполнена'),
    ('debt_blocked', 'Тех. долг'),
    ('debt_blocked', 'Приостановлена (разработка)'),
    ('debt_blocked', 'Приостановлена (требования)'),
    ('debt_blocked', 'Заблокирована (разработка)');

-- Маппинг custom fields OpenProject
INSERT INTO nsi.custom_field_def (
    field_key, source_kind, label, report_role, value_kind
) VALUES
    ('customField6', 'link', 'Технолог', 'technologist', 'user'),
    ('customField7', 'link', 'Разработчик', 'developer', 'user'),
    ('customField13', 'link', 'Тестировщик', 'tester', 'user'),
    ('customField10', 'link', 'Проектная команда', 'project_team_value', 'option')
ON CONFLICT (field_key) DO UPDATE SET
    source_kind = EXCLUDED.source_kind,
    label = EXCLUDED.label,
    report_role = EXCLUDED.report_role,
    value_kind = EXCLUDED.value_kind,
    updated_at = NOW();

-- Правила типов work package
INSERT INTO nsi.wp_type_rule (type_name, in_report, in_structure, parent_optional) VALUES
    ('Функц. задача', TRUE, FALSE, FALSE),
    ('Задача', TRUE, FALSE, FALSE),
    ('Ошибка', TRUE, FALSE, TRUE),
    ('Основание', FALSE, TRUE, TRUE),
    ('Направление', FALSE, TRUE, TRUE),
    ('Этап', FALSE, TRUE, FALSE),
    ('Запрос DevOps', FALSE, FALSE, TRUE)
ON CONFLICT (type_name) DO UPDATE SET
    in_report = EXCLUDED.in_report,
    in_structure = EXCLUDED.in_structure,
    parent_optional = EXCLUDED.parent_optional,
    updated_at = NOW();

-- Колонки матрицы руководителя
INSERT INTO nsi.manager_status_column (
    column_id, label, short_label, source_kind, status_name, sort_order
) VALUES
    ('new', 'Новая', 'Нов.', 'created', NULL, 1),
    ('prep', 'Подготовка требований', 'Подг.тр.', 'status', 'Подготовка требований', 2),
    ('req', 'Требования определены', 'Треб.', 'status', 'Требования определены', 3),
    ('planned', 'Запланирована к реализации', 'Запл.', 'status', 'Запланирована к реализации', 4),
    ('dev', 'В разработке', 'Разраб.', 'status', 'В разработке', 5),
    ('dev_done', 'Разработка завершена', 'Р.зав.', 'status', 'Разработка завершена', 6),
    ('paused', 'Приостановлена (разработка)', 'Пауза', 'status', 'Приостановлена (разработка)', 7),
    ('blocked', 'Заблокирована (разработка)', 'Блок.', 'status', 'Заблокирована (разработка)', 8),
    ('review', 'На проверке', 'Пров.', 'status', 'На проверке', 9),
    ('done', 'Выполнена', 'Вып.', 'status', 'Выполнена', 10)
ON CONFLICT (column_id) DO UPDATE SET
    label = EXCLUDED.label,
    short_label = EXCLUDED.short_label,
    source_kind = EXCLUDED.source_kind,
    status_name = EXCLUDED.status_name,
    sort_order = EXCLUDED.sort_order,
    updated_at = NOW();

-- Параметры отчёта
INSERT INTO nsi.report_param (key, value_text, value_int, value_ts) VALUES
    ('metrics_min_created_display', '01.01.2026', NULL, NULL),
    ('stale_scope_days', NULL, 365, NULL),
    ('metrics_min_created', NULL, NULL, '2026-01-01T00:00:00Z')
ON CONFLICT (key) DO UPDATE SET
    value_text = EXCLUDED.value_text,
    value_int = EXCLUDED.value_int,
    value_ts = EXCLUDED.value_ts,
    updated_at = NOW();

INSERT INTO nsi.report_param (key, value_text, value_int, value_ts) VALUES
    ('no_tech_excluded_project_teams', 'Архитектура, DevOps', NULL, NULL)
ON CONFLICT (key) DO UPDATE SET
    value_text = EXCLUDED.value_text,
    value_int = EXCLUDED.value_int,
    value_ts = EXCLUDED.value_ts,
    updated_at = NOW();

-- Исключения проверки «нет технолога» (разрешаются в id после sync ref_project)
INSERT INTO nsi._seed_excluded_project_name (project_name, reason) VALUES
    ('Архитектура, DevOps', 'no_tech_check'),
    ('Направление Frontend', 'no_tech_check'),
    ('Платформа', 'no_tech_check')
ON CONFLICT (project_name) DO UPDATE SET
    reason = EXCLUDED.reason;
