import {
  COMPLETED_WORK_ROLE_TABS,
  EXECUTOR_BUCKET_LEGEND,
  METRICS_MIN_CREATED_DISPLAY,
  NO_DEV_SECTION_DESC,
  NO_TECH_SECTION_DESC,
  STALE_SCOPE_DAYS,
  SUMMARY_TYPE_TABS,
} from '../constants/report.constants';
import {
  CompletedWorkByProjectReport,
  CompletedWorkReport,
  DebtBlockedSlice,
  ManagerReport,
  RatingRow,
  RegressionReport,
  ReportMeta,
  StatusStatsBundle,
  StaleReport,
  UnassignedReport,
  ViolationsReport,
} from '../models/report.models';
import { statusStatsGroupFieldKey, summaryTypeTabId } from './report.utils';
import { buildCompletedWorkRoleTableHtml } from './completed-work-export.utils';
import {
  buildCountRowsFromUnassigned,
  buildCrossTabTable,
  buildExecutorTreeTable,
  buildInteractiveFullReportBody,
  buildManagerMetricsTable,
  buildRatingTable,
  buildSimpleCountTable,
  buildStatusStatsTable,
  downloadFullHtmlDocument,
  downloadHtmlDocument,
  escapeHtml,
  exportDateStamp,
  htmlFilterDesc,
  htmlHeading,
  htmlParagraph,
  HtmlTocGroup,
} from './html-export.utils';

const EMPTY_DEBT_SLICE: DebtBlockedSlice = {
  total: 0,
  by_status: [],
  by_project: [],
  by_status_projects: [],
  task_ids: [],
};

const DEBT_TABS = [
  { id: 'all', label: 'Всего', key: 'all' },
  { id: 'days_30', label: 'Последние 30 дней', key: 'days_30' },
  { id: 'days_14', label: 'Последние 14 дней', key: 'days_14' },
  { id: 'days_7', label: 'Последние 7 дней', key: 'days_7' },
] as const;

export interface FullReportExportContext {
  filterDesc: string;
  totalTasksAll: number;
  generatedAt?: string;
  source?: string;
  weekReport: ManagerReport | null | undefined;
  monthCurrent: ManagerReport | null | undefined;
  monthPrev: ManagerReport | null | undefined;
  summaryStatusBundle: StatusStatsBundle | null | undefined;
  summaryMeta: Partial<ReportMeta>;
  completedWorkReport: CompletedWorkReport | null;
  completedWorkProjects: CompletedWorkByProjectReport | null | undefined;
  gapsMeta: Partial<ReportMeta>;
  violations: ViolationsReport | null | undefined;
  parentOptionalTypes: string[];
  debtBlocked: Record<string, DebtBlockedSlice> | null | undefined;
  stale2w: StaleReport | null | undefined;
  stale1m: StaleReport | null | undefined;
  regressionsTech: RegressionReport | null | undefined;
  regressionsDev: RegressionReport | null | undefined;
  ratingsMeta: Partial<ReportMeta>;
}

interface HtmlExportSectionDef {
  id: string;
  title: string;
  build: (ctx: FullReportExportContext) => string[];
}

function appendManagerReportBody(
  parts: string[],
  report: ManagerReport,
  options: {
    showMetricDelta?: boolean;
    showPeriodCreated?: boolean;
    includeMetrics?: boolean;
    deltaColumnLabel?: string;
  } = {},
): void {
  const showMetricDelta = options.showMetricDelta ?? false;
  const showPeriodCreated = options.showPeriodCreated ?? showMetricDelta;
  const includeMetrics = options.includeMetrics ?? true;
  const deltaColumnLabel = options.deltaColumnLabel ?? 'Δ за 7 дней';

  parts.push(
    htmlParagraph(
      `<strong>${escapeHtml(report.period.label)}</strong> (${escapeHtml(report.period.from_display)} — ${escapeHtml(report.period.to_display)}). Снимок на ${escapeHtml(report.period.reference)}.`,
    ),
  );

  if (includeMetrics) {
    parts.push(
      buildManagerMetricsTable(
        report.summary,
        report.summary_previous,
        showMetricDelta,
        showPeriodCreated,
        deltaColumnLabel,
      ),
    );
  }

  parts.push(
    htmlHeading(3, 'Статистика по проектам'),
    htmlParagraph(
      'Уникальные задачи, вошедшие в статус за период. «Новая» — по дате создания; остальные — по переходу в статус из истории. Колонки «>2 нед.» и «>1 мес.» — снимок без движения на дату отчёта.',
    ),
    buildStatusStatsTable(report.stats_by_project, {
      rowHeader: 'Проект',
      showTotal: false,
      stale2wByProject: report.stale_by_project_2w,
      stale1mByProject: report.stale_by_project_1m,
    }),
  );
}

export function buildManagerWeekParts(report: ManagerReport | null | undefined, totalTasksAll: number): string[] {
  const parts = [
    htmlParagraph(
      `Фильтр периода в шапке не применяется — учитываются все ${totalTasksAll} задач выгрузки.`,
    ),
  ];
  if (report) {
    appendManagerReportBody(parts, report, {
      showMetricDelta: true,
      showPeriodCreated: true,
    });
  } else {
    parts.push(htmlParagraph('<span class="muted">Данные отчёта не загружены.</span>'));
  }
  return parts;
}

export function buildManagerMonthParts(
  monthCurrent: ManagerReport | null | undefined,
  monthPrev: ManagerReport | null | undefined,
  totalTasksAll: number,
): string[] {
  const parts = [
    htmlParagraph(
      `Фильтр периода в шапке не применяется — учитываются все ${totalTasksAll} задач выгрузки.`,
    ),
  ];

  if (monthCurrent) {
    parts.push(htmlHeading(3, 'Текущий месяц'));
    appendManagerReportBody(parts, monthCurrent, {
      showMetricDelta: true,
      showPeriodCreated: true,
      deltaColumnLabel: 'Δ с начала месяца',
    });
  } else {
    parts.push(htmlParagraph('Данные текущего месяца не загружены.'));
  }

  if (monthPrev) {
    parts.push(htmlHeading(3, 'Предыдущий месяц'));
    appendManagerReportBody(parts, monthPrev, { includeMetrics: false });
  } else {
    parts.push(htmlParagraph('Данные предыдущего месяца не загружены.'));
  }

  return parts;
}

export function buildSummaryStatusParts(
  rowHeader: string,
  bundle: StatusStatsBundle | null | undefined,
  groupField: 'project' | 'project_team' | 'author',
  filterDesc: string,
): string[] {
  const bundleKey = statusStatsGroupFieldKey(groupField);
  const groupData = bundle?.[bundleKey as keyof StatusStatsBundle] as
    | Record<string, import('../models/report.models').StatusStatsRow[]>
    | undefined;

  const parts = [htmlFilterDesc(filterDesc)];

  for (const tab of SUMMARY_TYPE_TABS) {
    const typeKey = summaryTypeTabId(tab.type ?? null);
    const rows = groupData?.[typeKey] ?? [];
    parts.push(htmlHeading(3, tab.label));
    parts.push(
      htmlParagraph(
        'Уникальные задачи, вошедшие в статус за период фильтра. «Новая» — по дате создания; остальные — по переходу в статус из истории.',
      ),
    );
    parts.push(buildStatusStatsTable(rows, { rowHeader, showTotal: true }));
    parts.push(
      htmlParagraph(
        '<span class="muted">Σ по строке — сумма по колонкам (одна задача может учитываться в нескольких статусах).</span>',
      ),
    );
  }

  return parts;
}

export function buildExecutorsProjectsParts(meta: Partial<ReportMeta>, filterDesc: string): string[] {
  const parts = [
    htmlFilterDesc(filterDesc),
    htmlParagraph(
      '<strong>Запл.</strong> — запланировано, <strong>В раб.</strong> — в работе, <strong>Вып.</strong> — выполнено по роли.',
    ),
    '<ul>',
  ];

  EXECUTOR_BUCKET_LEGEND.forEach((rule) => {
    parts.push(
      `<li><strong>${escapeHtml(rule.role)}:</strong> Запл. — ${escapeHtml(rule.planned)}; В раб. — ${escapeHtml(rule.in_progress)}; Вып. — ${escapeHtml(rule.done)}.</li>`,
    );
  });
  parts.push('</ul>');

  for (const tab of SUMMARY_TYPE_TABS) {
    const typeKey = summaryTypeTabId(tab.type ?? null);
    const rows = meta.executors_by_type?.[typeKey] ?? meta.executors_by_project ?? [];
    parts.push(htmlHeading(3, tab.label));
    parts.push(buildExecutorTreeTable(rows));
  }

  return parts;
}

export function buildCompletedWorkParts(report: CompletedWorkReport | null, filterDesc: string): string[] {
  const parts = [htmlFilterDesc(filterDesc)];

  if (!report) {
    parts.push(htmlParagraph('<span class="muted">Данные не загружены.</span>'));
    return parts;
  }

  parts.push(htmlParagraph(`Всего уникальных задач: <strong>${report.total}</strong>.`));

  for (const tab of COMPLETED_WORK_ROLE_TABS) {
    const roleData = report.by_role?.[tab.role] ?? { total: 0, rows: [] };
    parts.push(htmlHeading(3, `${tab.label} (${tab.role})`));
    parts.push(htmlParagraph(`Уникальных задач: <strong>${roleData.total}</strong>.`));
    if (!roleData.rows.length) {
      parts.push(htmlParagraph('Нет данных.'));
    } else {
      parts.push(buildCompletedWorkRoleTableHtml(roleData.rows, { grouped: true }));
    }
  }

  return parts;
}

function buildCompletedWorkProjectsTable(report: CompletedWorkByProjectReport): string {
  const parts = [
    htmlParagraph(`Элементов структуры в отчёте: <strong>${report.total}</strong>.`),
    '<table>',
    '<thead><tr>',
    '<th>Проект</th>',
    '<th>Структура</th>',
    '<th>Прогресс</th>',
    '<th>Дата начала</th>',
    '<th>Дата окончания</th>',
    '<th>Количество</th>',
    '</tr></thead><tbody>',
  ];

  if (!report.rows.length) {
    parts.push('<tr><td colspan="6">Нет данных.</td></tr>');
  } else {
    report.rows.forEach((row) => {
      if (!row.hierarchy.length) {
        parts.push(
          '<tr>',
          `<td>${escapeHtml(row.project)}</td>`,
          '<td class="muted">—</td>',
          '<td>—</td><td>—</td><td>—</td><td>—</td>',
          '</tr>',
        );
        return;
      }

      row.hierarchy.forEach((line, index) => {
        const indent = '&nbsp;'.repeat(line.depth * 3);
        parts.push(
          '<tr>',
          index === 0 ? `<td rowspan="${row.hierarchy.length}">${escapeHtml(row.project)}</td>` : '',
          `<td>${indent}${escapeHtml(`${line.number}.${line.subject}`)} (${escapeHtml(line.type)})</td>`,
          `<td>${line.progress}%</td>`,
          `<td>${escapeHtml(line.start_date)}</td>`,
          `<td>${escapeHtml(line.due_date)}</td>`,
          `<td>${line.task_count}</td>`,
          '</tr>',
        );
      });
    });
  }

  parts.push('</tbody></table>');
  return parts.join('');
}

export function buildCompletedWorkProjectsParts(
  report: CompletedWorkByProjectReport | null | undefined,
): string[] {
  if (!report) {
    return [
      htmlParagraph(
        'Невыполненные элементы структуры по проекту. Фильтр периода в шапке не применяется.',
      ),
      htmlParagraph('<span class="muted">Данные не загружены.</span>'),
    ];
  }

  return [
    htmlParagraph(
      'Невыполненные элементы структуры по проекту. Фильтр периода в шапке не применяется.',
    ),
    buildCompletedWorkProjectsTable(report),
  ];
}

export function buildUnassignedParts(title: string, report: UnassignedReport | undefined): string[] {
  const data = report ?? { total: 0, rows: [] };
  return [
    htmlParagraph(
      `Фильтр периода в шапке не применяется. Учитываются только задачи, созданные с ${METRICS_MIN_CREATED_DISPLAY}.`,
    ),
    htmlParagraph(`Всего задач без назначения: <strong>${data.total}</strong>.`),
    buildSimpleCountTable(buildCountRowsFromUnassigned(data.rows), 'Проект'),
  ];
}

export function buildViolationsParts(
  data: ViolationsReport | null | undefined,
  filterDesc: string,
  allowedTypesText: string,
): string[] {
  if (!data) {
    return [htmlFilterDesc(filterDesc), htmlParagraph('<span class="muted">Данные не загружены.</span>')];
  }

  const parts = [
    htmlFilterDesc(filterDesc),
    htmlParagraph(
      `Правило: без родительской задачи допустимы только типы ${escapeHtml(allowedTypesText)}. Нарушений в выборке: <strong>${data.total}</strong>.`,
    ),
  ];

  if (data.total) {
    parts.push(htmlHeading(4, 'По типам'));
    parts.push(buildSimpleCountTable(data.by_type, 'Тип'));
    parts.push(htmlHeading(4, 'По проектам'));
    parts.push(buildSimpleCountTable(data.by_project, 'Проект'));
  } else {
    parts.push(htmlParagraph('<span class="muted">Нарушений не найдено.</span>'));
  }

  return parts;
}

export function buildDebtBlockedParts(
  debtBlocked: Record<string, DebtBlockedSlice> | null | undefined,
  totalTasksAll: number,
): string[] {
  const parts = [
    htmlParagraph(
      `Тех. долг, приостановленные и заблокированные; фильтр периода не применяется. Учитываются все ${totalTasksAll} задач выгрузки.`,
    ),
  ];

  for (const tab of DEBT_TABS) {
    const slice = debtBlocked?.[tab.key] ?? EMPTY_DEBT_SLICE;
    parts.push(htmlHeading(3, tab.label));
    parts.push(htmlParagraph(`Задач в срезе: <strong>${slice.total}</strong>.`));

    if (slice.total) {
      parts.push(htmlHeading(4, 'По статусам'));
      parts.push(buildSimpleCountTable(slice.by_status, 'Статус'));
      parts.push(htmlHeading(4, 'По проектам'));
      parts.push(buildSimpleCountTable(slice.by_project, 'Проект'));
      parts.push(htmlHeading(4, 'Статус → проект'));
      parts.push(buildCrossTabTable(slice.by_status_projects, 'Статус'));
    } else {
      parts.push(htmlParagraph('<span class="muted">Нет задач в этом срезе.</span>'));
    }
  }

  return parts;
}

export function buildStaleParts(title: string, stale: StaleReport | null | undefined, staleScopeDays: number): string[] {
  const data = stale ?? {
    total: 0,
    task_ids: [],
    reference_date: '—',
    scope_from_date: '—',
    cutoff_date: '—',
    by_status_projects: [],
  };

  return [
    htmlParagraph(
      `Фильтр периода в шапке не применяется. Учитываются только задачи, созданные с ${METRICS_MIN_CREATED_DISPLAY}. Последняя смена статуса — за последние ${staleScopeDays} дней (не старше года).`,
    ),
    htmlParagraph(
      `На дату отчёта (${escapeHtml(data.reference_date)}): последняя смена статуса не раньше <strong>${escapeHtml(data.scope_from_date)}</strong> и раньше <strong>${escapeHtml(data.cutoff_date)}</strong>. Всего: <strong>${data.total}</strong>.`,
    ),
    buildCrossTabTable(data.by_status_projects, 'Статус'),
  ];
}

export function buildRegressionsParts(
  report: RegressionReport | null | undefined,
  executorCol: string,
  filterDesc: string,
): string[] {
  if (!report) {
    return [htmlFilterDesc(filterDesc), htmlParagraph('<span class="muted">Данные не загружены.</span>')];
  }

  const parts = [
    htmlFilterDesc(filterDesc),
    htmlParagraph(`Правило регрессии: <strong>${escapeHtml(report.rule)}</strong>.`),
    htmlParagraph(
      `Событий регрессии: <strong>${report.total}</strong>, уникальных задач: <strong>${report.task_ids.length}</strong>.`,
    ),
  ];

  if (report.total) {
    parts.push(htmlHeading(4, `По ${executorCol}`));
    parts.push(buildSimpleCountTable(report.by_executor, executorCol));
    parts.push(htmlHeading(4, 'По проектам'));
    parts.push(buildSimpleCountTable(report.by_project, 'Проект'));
  } else {
    parts.push(htmlParagraph('<span class="muted">Регрессий за выбранный период не найдено.</span>'));
  }

  return parts;
}

export function buildRatingParts(rows: RatingRow[] | undefined, filterDesc: string): string[] {
  return [htmlFilterDesc(filterDesc), buildRatingTable(rows ?? [])];
}

const FULL_EXPORT_SECTIONS: HtmlExportSectionDef[] = [
  {
    id: 'report-week',
    title: 'Отчёт за неделю',
    build: (ctx) => buildManagerWeekParts(ctx.weekReport, ctx.totalTasksAll),
  },
  {
    id: 'report-month',
    title: 'Отчёт за месяц',
    build: (ctx) => buildManagerMonthParts(ctx.monthCurrent, ctx.monthPrev, ctx.totalTasksAll),
  },
  {
    id: 'projects',
    title: 'Проекты × статусы',
    build: (ctx) => buildSummaryStatusParts('Проект', ctx.summaryStatusBundle, 'project', ctx.filterDesc),
  },
  {
    id: 'teams',
    title: 'Проектные команды × статусы',
    build: (ctx) => buildSummaryStatusParts('Команда', ctx.summaryStatusBundle, 'project_team', ctx.filterDesc),
  },
  {
    id: 'authors',
    title: 'Авторы × статусы',
    build: (ctx) => buildSummaryStatusParts('Автор', ctx.summaryStatusBundle, 'author', ctx.filterDesc),
  },
  {
    id: 'exec-projects',
    title: 'Исполнители × проекты',
    build: (ctx) => buildExecutorsProjectsParts(ctx.summaryMeta, ctx.filterDesc),
  },
  {
    id: 'completed-work',
    title: 'Отчет по исполнителям',
    build: (ctx) => buildCompletedWorkParts(ctx.completedWorkReport, ctx.filterDesc),
  },
  {
    id: 'completed-work-projects',
    title: 'Отчет по проектам',
    build: (ctx) => buildCompletedWorkProjectsParts(ctx.completedWorkProjects),
  },
  {
    id: 'no-dev',
    title: 'Без разработчика',
    build: (ctx) => [
      htmlParagraph(escapeHtml(NO_DEV_SECTION_DESC)),
      ...buildUnassignedParts('Без разработчика', ctx.gapsMeta.no_developer),
    ],
  },
  {
    id: 'no-tech',
    title: 'Без технолога',
    build: (ctx) => [
      htmlParagraph(escapeHtml(NO_TECH_SECTION_DESC)),
      ...buildUnassignedParts('Без технолога', ctx.gapsMeta.no_technologist),
    ],
  },
  {
    id: 'no-test',
    title: 'Без тестировщика',
    build: (ctx) => [
      htmlParagraph('Пустой «Тестировщик»; статусы: «На проверке», «Выполнена».'),
      ...buildUnassignedParts('Без тестировщика', ctx.gapsMeta.no_tester),
    ],
  },
  {
    id: 'violations',
    title: 'Нарушение иерархии',
    build: (ctx) =>
      buildViolationsParts(
        ctx.violations,
        ctx.filterDesc,
        ctx.parentOptionalTypes.map((t) => `«${t}»`).join(', '),
      ),
  },
  {
    id: 'debt-blocked',
    title: 'Тех. долг / стоп',
    build: (ctx) => buildDebtBlockedParts(ctx.debtBlocked, ctx.totalTasksAll),
  },
  {
    id: 'stale-2w',
    title: 'Без смены статуса > 2 нед.',
    build: (ctx) => buildStaleParts('Без смены статуса > 2 нед.', ctx.stale2w, STALE_SCOPE_DAYS),
  },
  {
    id: 'stale-1m',
    title: 'Без смены статуса > 1 мес.',
    build: (ctx) => buildStaleParts('Без смены статуса > 1 мес.', ctx.stale1m, STALE_SCOPE_DAYS),
  },
  {
    id: 'regressions-tech',
    title: 'Регрессии по технологам',
    build: (ctx) => buildRegressionsParts(ctx.regressionsTech, 'Технолог', ctx.filterDesc),
  },
  {
    id: 'regressions-dev',
    title: 'Регрессии по разработчикам',
    build: (ctx) => buildRegressionsParts(ctx.regressionsDev, 'Разработчик', ctx.filterDesc),
  },
  {
    id: 'rating-tech',
    title: 'Рейтинг технологов',
    build: (ctx) => buildRatingParts(ctx.ratingsMeta.rating_technologist, ctx.filterDesc),
  },
  {
    id: 'rating-dev',
    title: 'Рейтинг разработчиков',
    build: (ctx) => buildRatingParts(ctx.ratingsMeta.rating_developer, ctx.filterDesc),
  },
  {
    id: 'rating-test',
    title: 'Рейтинг тестировщиков',
    build: (ctx) => buildRatingParts(ctx.ratingsMeta.rating_tester, ctx.filterDesc),
  },
];

const FULL_EXPORT_NAV_GROUPS: { label: string; sectionIds: string[] }[] = [
  {
    label: 'Отчёты руководителя',
    sectionIds: ['report-week', 'report-month'],
  },
  {
    label: 'Сводка',
    sectionIds: [
      'projects',
      'teams',
      'authors',
      'exec-projects',
      'completed-work',
      'completed-work-projects',
    ],
  },
  {
    label: 'Пробелы ведения',
    sectionIds: ['no-dev', 'no-tech', 'no-test', 'violations'],
  },
  {
    label: 'Риски',
    sectionIds: ['debt-blocked', 'stale-2w', 'stale-1m'],
  },
  {
    label: 'Регрессии',
    sectionIds: ['regressions-tech', 'regressions-dev'],
  },
  {
    label: 'Рейтинги',
    sectionIds: ['rating-tech', 'rating-dev', 'rating-test'],
  },
];

function buildFullExportTocGroups(): HtmlTocGroup[] {
  const sectionById = new Map(FULL_EXPORT_SECTIONS.map((section) => [section.id, section]));

  return FULL_EXPORT_NAV_GROUPS.map((group) => ({
    label: group.label,
    items: group.sectionIds
      .map((id) => sectionById.get(id))
      .filter((section): section is HtmlExportSectionDef => !!section)
      .map((section) => ({ id: section.id, title: section.title })),
  }));
}

function slugFilename(title: string, fallback: string): string {
  const slug = title
    .toLowerCase()
    .replace(/[^a-zа-я0-9]+/gi, '-')
    .replace(/^-|-$/g, '');
  return `${slug || fallback}-${exportDateStamp()}.html`;
}

export function exportManagerWeekHtml(report: ManagerReport | null, totalTasksAll: number): void {
  if (!report) return;
  downloadHtmlDocument(
    'Отчёт за неделю',
    [htmlHeading(2, 'Отчёт за неделю'), ...buildManagerWeekParts(report, totalTasksAll)],
    `report-week-${exportDateStamp()}.html`,
  );
}

export function exportManagerMonthHtml(
  monthCurrent: ManagerReport | null | undefined,
  monthPrev: ManagerReport | null | undefined,
  totalTasksAll: number,
): void {
  downloadHtmlDocument(
    'Отчёт за месяц',
    [htmlHeading(2, 'Отчёт за месяц'), ...buildManagerMonthParts(monthCurrent, monthPrev, totalTasksAll)],
    `report-month-${exportDateStamp()}.html`,
  );
}

export function exportSummaryStatusHtml(
  title: string,
  rowHeader: string,
  bundle: StatusStatsBundle | null | undefined,
  groupField: 'project' | 'project_team' | 'author',
  filterDesc: string,
): void {
  downloadHtmlDocument(
    title,
    [htmlHeading(2, title), ...buildSummaryStatusParts(rowHeader, bundle, groupField, filterDesc)],
    slugFilename(title, 'summary-status'),
  );
}

export function exportExecutorsProjectsHtml(meta: Partial<ReportMeta>, filterDesc: string): void {
  downloadHtmlDocument(
    'Исполнители × проекты',
    [htmlHeading(2, 'Исполнители × проекты'), ...buildExecutorsProjectsParts(meta, filterDesc)],
    `executors-projects-${exportDateStamp()}.html`,
  );
}

export function exportCompletedWorkHtml(report: CompletedWorkReport, filterDesc: string): void {
  downloadHtmlDocument(
    'Отчет по исполнителям',
    [htmlHeading(2, 'Отчет по исполнителям'), ...buildCompletedWorkParts(report, filterDesc)],
    `completed-work-${exportDateStamp()}.html`,
  );
}

export function exportCompletedWorkProjectsHtml(report: CompletedWorkByProjectReport | null | undefined): void {
  if (!report) return;
  downloadHtmlDocument(
    'Отчет по проектам',
    [htmlHeading(2, 'Отчет по проектам'), ...buildCompletedWorkProjectsParts(report)],
    `completed-work-projects-${exportDateStamp()}.html`,
  );
}

export function exportUnassignedHtml(title: string, report: UnassignedReport): void {
  downloadHtmlDocument(
    title,
    [htmlHeading(2, title), ...buildUnassignedParts(title, report)],
    slugFilename(title, 'unassigned'),
  );
}

export function exportViolationsHtml(
  data: ViolationsReport | null | undefined,
  filterDesc: string,
  allowedTypesText: string,
): void {
  if (!data) return;
  downloadHtmlDocument(
    'Нарушение иерархии',
    [htmlHeading(2, 'Нарушение иерархии'), ...buildViolationsParts(data, filterDesc, allowedTypesText)],
    `violations-${exportDateStamp()}.html`,
  );
}

export function exportDebtBlockedHtml(
  debtBlocked: Record<string, DebtBlockedSlice> | null | undefined,
  totalTasksAll: number,
): void {
  downloadHtmlDocument(
    'Тех. долг / стоп',
    [htmlHeading(2, 'Тех. долг / стоп'), ...buildDebtBlockedParts(debtBlocked, totalTasksAll)],
    `debt-blocked-${exportDateStamp()}.html`,
  );
}

export function exportStaleHtml(title: string, stale: StaleReport, staleScopeDays: number): void {
  downloadHtmlDocument(
    title,
    [htmlHeading(2, title), ...buildStaleParts(title, stale, staleScopeDays)],
    slugFilename(title, 'stale'),
  );
}

export function exportRegressionsHtml(
  title: string,
  report: RegressionReport | null | undefined,
  executorCol: string,
  filterDesc: string,
): void {
  if (!report) return;
  downloadHtmlDocument(
    title,
    [htmlHeading(2, title), ...buildRegressionsParts(report, executorCol, filterDesc)],
    slugFilename(title, 'regressions'),
  );
}

export function exportRatingHtml(title: string, rows: RatingRow[], filterDesc: string): void {
  downloadHtmlDocument(
    title,
    [htmlHeading(2, title), ...buildRatingParts(rows, filterDesc)],
    slugFilename(title, 'rating'),
  );
}

export function exportFullReportHtml(ctx: FullReportExportContext): void {
  const headerParts = [
    '<h1>Полный отчёт по проектам GVC</h1>',
    htmlParagraph(
      [
        ctx.source ? `Источник: ${escapeHtml(ctx.source)}.` : '',
        ctx.generatedAt ? `Сформирован: ${escapeHtml(ctx.generatedAt)}.` : '',
        `В выгрузке: ${ctx.totalTasksAll} задач.`,
      ]
        .filter(Boolean)
        .join(' '),
    ),
    htmlFilterDesc(ctx.filterDesc),
  ];

  const panels = FULL_EXPORT_SECTIONS.map(({ id, title, build }) => ({
    id,
    title,
    parts: build(ctx),
  }));

  const bodyParts = buildInteractiveFullReportBody(headerParts, buildFullExportTocGroups(), panels);

  downloadFullHtmlDocument('Полный отчёт GVC', bodyParts, `full-report-${exportDateStamp()}.html`);
}

export function buildFullReportExportContext(
  data: {
    manifest: () => { meta: { total_tasks_all: number; source: string; generated_at: string; parent_optional_types?: string[] } } | null;
    managerData: () => { manager_reports?: { week?: ManagerReport; month_current?: ManagerReport; month_prev?: ManagerReport } };
    summaryStatusBundle: () => StatusStatsBundle;
    summaryMeta: () => Partial<ReportMeta>;
    gapsMeta: () => Partial<ReportMeta>;
    gapsViolations: () => ViolationsReport | null;
    risksData: () => { full_export?: { debt_blocked?: Record<string, DebtBlockedSlice>; stale?: Record<string, StaleReport> } };
    regressionsData: () => Record<string, RegressionReport>;
    ratingsMeta: () => Partial<ReportMeta>;
    completedWorkProjectsData: () => CompletedWorkByProjectReport | null;
    allTasks: () => import('../models/report.models').ReportTask[];
    statusHistoryMap: () => Record<string, import('../models/report.models').StatusHistoryEntry[]> | null;
  },
  filterDesc: string,
  completedWorkReport: CompletedWorkReport | null,
): FullReportExportContext {
  const manifest = data.manifest()?.meta;
  const managerReports = data.managerData().manager_reports ?? {};
  const risks = data.risksData().full_export;

  return {
    filterDesc,
    totalTasksAll: manifest?.total_tasks_all ?? 0,
    generatedAt: manifest?.generated_at,
    source: manifest?.source,
    weekReport: managerReports.week,
    monthCurrent: managerReports.month_current,
    monthPrev: managerReports.month_prev,
    summaryStatusBundle: data.summaryStatusBundle(),
    summaryMeta: data.summaryMeta(),
    completedWorkReport,
    completedWorkProjects: data.completedWorkProjectsData(),
    gapsMeta: data.gapsMeta(),
    violations: data.gapsViolations(),
    parentOptionalTypes: manifest?.parent_optional_types ?? [
      'Основание',
      'Направление',
      'Запрос DevOps',
      'Ошибка',
    ],
    debtBlocked: risks?.debt_blocked,
    stale2w: risks?.stale?.['days_14'],
    stale1m: risks?.stale?.['days_30'],
    regressionsTech: data.regressionsData()['tech'],
    regressionsDev: data.regressionsData()['dev'],
    ratingsMeta: data.ratingsMeta(),
  };
}
