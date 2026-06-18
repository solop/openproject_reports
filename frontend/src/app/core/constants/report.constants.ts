const TYPE_FUNCTIONAL_TASK = 'Функц. задача';
const TYPE_DEVOPS_REQUEST = 'Запрос DevOps';
export const STALE_SCOPE_DAYS = 365;
export const METRICS_MIN_CREATED_DISPLAY = '01.01.2026';

export const MANAGER_STATUS_COLUMNS = [
  { id: 'new', label: 'Новая', short: 'Нов.', source: 'created' },
  { id: 'prep', label: 'Подготовка требований', short: 'Подг.тр.', status: 'Подготовка требований' },
  { id: 'req', label: 'Требования определены', short: 'Треб.', status: 'Требования определены' },
  { id: 'planned', label: 'Запланирована к реализации', short: 'Запл.', status: 'Запланирована к реализации' },
  { id: 'dev', label: 'В разработке', short: 'Разраб.', status: 'В разработке' },
  { id: 'dev_done', label: 'Разработка завершена', short: 'Р.зав.', status: 'Разработка завершена' },
  { id: 'paused', label: 'Приостановлена (разработка)', short: 'Пауза', status: 'Приостановлена (разработка)' },
  { id: 'blocked', label: 'Заблокирована (разработка)', short: 'Блок.', status: 'Заблокирована (разработка)' },
  { id: 'review', label: 'На проверке', short: 'Пров.', status: 'На проверке' },
  { id: 'done', label: 'Выполнена', short: 'Вып.', status: 'Выполнена' },
] as const;

export const SUMMARY_TYPE_TABS = [
  { id: 'all', label: 'Все', type: null as string | null },
  { id: 'functional', label: 'Функц. задачи', type: TYPE_FUNCTIONAL_TASK },
  { id: 'task', label: 'Задачи', type: 'Задача' },
  { id: 'error', label: 'Ошибки', type: 'Ошибка' },
  { id: 'devops', label: 'Запросы DevOps', type: TYPE_DEVOPS_REQUEST },
] as const;

export const COMPLETED_WORK_ROLE_TABS = [
  { id: 'tech', label: 'Технологи', role: 'Технолог' },
  { id: 'dev', label: 'Разработчики', role: 'Разработчик' },
  { id: 'test', label: 'Тестировщики', role: 'Тестировщик' },
] as const;

export const FILTER_MODE_LABELS: Record<string, string> = {
  created: 'Создано',
  status_changed: 'Последняя смена статуса',
};

export const NO_DEV_SECTION_DESC =
  'Пустой «Разработчик»; статусы разработки и проверки. Функц. задачи не включаются.';

export const NO_TECH_SECTION_DESC =
  'Пустой «Технолог»; статусы от подготовки требований до выполнения. Исключены проекты Frontend, Платформа и команда «Архитектура, DevOps».';

/** Правила колонок Запл./В раб./Вып. в «Исполнители × проекты» (все типы задач). */
export const EXECUTOR_BUCKET_LEGEND = [
  {
    role: 'Технолог',
    planned: 'текущий статус «Новая»',
    in_progress: '«Подготовка требований»',
    done: 'в истории «Требования определены», сейчас не «Подготовка требований»',
  },
  {
    role: 'Разработчик',
    planned: '«Запланирована к реализации»',
    in_progress: '«В разработке»',
    done: 'в истории «Разработка завершена», сейчас не «В разработке» и не «Приостановлена (разработка)»',
  },
  {
    role: 'Тестировщик',
    planned: '«Разработка завершена»',
    in_progress: '«На проверке»',
    done: 'в истории «Выполнена» или переход «На проверке» → «В разработке»',
  },
] as const;
