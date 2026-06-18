import { MANAGER_STATUS_COLUMNS } from '../constants/report.constants';
import {
  CrossTabRow,
  ExecutorProjectRow,
  ExecutorRow,
  ManagerReportSummary,
  ManagerReportSummaryPrevious,
  RatingRow,
  StatusStatsRow,
} from '../models/report.models';

export const HTML_EXPORT_STYLES = [
  'body{font-family:Segoe UI,system-ui,sans-serif;margin:20px;line-height:1.4}',
  'table{border-collapse:collapse;width:100%;margin:12px 0 24px;font-size:13px}',
  'th,td{border:1px solid #ccc;padding:6px 8px;text-align:left}',
  'th{background:#f0f4f8}',
  'h2{margin:0 0 8px}h3{margin:24px 0 8px}h4{margin:16px 0 8px}',
  'ul,ol{margin:8px 0 16px}.muted{color:#666}',
  'tr.nested td:first-child{padding-left:24px}',
  'tr.totals-row td{font-weight:bold;background:#f8fafc}',
].join('');

export const FULL_REPORT_EXTRA_STYLES = [
  'body.full-report{margin:0;background:#fff;color:#1a1a1a}',
  '.full-report-header{padding:16px 20px;border-bottom:1px solid #dde3ea;background:#f8fafc}',
  '.full-report-header h1{margin:0 0 8px;font-size:1.35rem}',
  '.full-report-layout{display:flex;min-height:calc(100vh - 120px)}',
  '.full-report-toc{width:300px;flex-shrink:0;border-right:1px solid #dde3ea;padding:16px 12px;overflow-y:auto;position:sticky;top:0;align-self:flex-start;max-height:100vh;background:#fbfcfd}',
  '.full-report-content{flex:1;min-width:0;padding:20px 28px;overflow-y:auto}',
  '.toc-title{margin:0 0 16px;font-size:1rem}',
  '.toc-group{margin-bottom:18px}',
  '.toc-group-label{font-weight:600;font-size:11px;letter-spacing:.04em;text-transform:uppercase;color:#64748b;margin:0 0 6px;padding:0 8px}',
  '.toc-item{display:block;width:100%;text-align:left;border:none;background:transparent;padding:8px 10px;border-radius:6px;cursor:pointer;font:inherit;font-size:13px;color:#1e293b;line-height:1.35}',
  '.toc-item:hover{background:#eef2f6}',
  '.toc-item.active{background:#dbeafe;color:#0b57d0;font-weight:600}',
  '.report-panel{display:none}',
  '.report-panel.active{display:block}',
  '.report-panel>h2{margin-top:0}',
  '.report-meta{margin-bottom:0}',
].join('');

export const FULL_REPORT_INTERACTIVE_SCRIPT = [
  '<script>',
  '(function(){',
  'var items=document.querySelectorAll(".toc-item");',
  'var panels=document.querySelectorAll(".report-panel");',
  'function show(id){',
  'items.forEach(function(el){el.classList.toggle("active",el.dataset.section===id);});',
  'panels.forEach(function(el){el.classList.toggle("active",el.dataset.section===id);});',
  '}',
  'items.forEach(function(el){',
  'el.addEventListener("click",function(){show(el.dataset.section);});',
  '});',
  '})();',
  '</script>',
].join('');

export function downloadBlob(blob: Blob, filename: string): void {
  const url = URL.createObjectURL(blob);
  const anchor = document.createElement('a');
  anchor.href = url;
  anchor.download = filename;
  anchor.click();
  URL.revokeObjectURL(url);
}

export function exportDateStamp(): string {
  const now = new Date();
  const pad = (n: number) => String(n).padStart(2, '0');
  return `${now.getFullYear()}-${pad(now.getMonth() + 1)}-${pad(now.getDate())}`;
}

export function escapeHtml(value: string): string {
  return value
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;');
}

export function downloadHtmlDocument(title: string, bodyParts: string[], filename: string): void {
  downloadStyledHtmlDocument(title, bodyParts, filename, HTML_EXPORT_STYLES);
}

export function downloadFullHtmlDocument(title: string, bodyParts: string[], filename: string): void {
  downloadStyledHtmlDocument(title, bodyParts, filename, HTML_EXPORT_STYLES + FULL_REPORT_EXTRA_STYLES, 'full-report');
}

export interface HtmlTocGroup {
  label: string;
  items: { id: string; title: string }[];
}

export interface HtmlReportPanel {
  id: string;
  title: string;
  parts: string[];
}

export function buildInteractiveFullReportBody(
  headerParts: string[],
  groups: HtmlTocGroup[],
  panels: HtmlReportPanel[],
): string[] {
  const firstId = groups.find((group) => group.items.length)?.items[0]?.id ?? panels[0]?.id ?? '';

  const tocHtml = groups
    .map((group) => {
      if (!group.items.length) {
        return '';
      }
      const itemsHtml = group.items
        .map(
          (item) =>
            `<button type="button" class="toc-item${item.id === firstId ? ' active' : ''}" data-section="${escapeHtml(item.id)}">${escapeHtml(item.title)}</button>`,
        )
        .join('');
      return `<div class="toc-group"><div class="toc-group-label">${escapeHtml(group.label)}</div>${itemsHtml}</div>`;
    })
    .join('');

  const panelsHtml = panels
    .map(
      (panel) =>
        `<section class="report-panel${panel.id === firstId ? ' active' : ''}" data-section="${escapeHtml(panel.id)}"><h2>${escapeHtml(panel.title)}</h2>${panel.parts.join('')}</section>`,
    )
    .join('');

  return [
    `<header class="full-report-header">${headerParts.join('')}</header>`,
    '<div class="full-report-layout">',
    `<aside class="full-report-toc"><h2 class="toc-title">Оглавление</h2>${tocHtml}</aside>`,
    `<main class="full-report-content">${panelsHtml}</main>`,
    '</div>',
    FULL_REPORT_INTERACTIVE_SCRIPT,
  ];
}

function downloadStyledHtmlDocument(
  title: string,
  bodyParts: string[],
  filename: string,
  styles: string,
  bodyClass = '',
): void {
  const bodyAttr = bodyClass ? ` class="${bodyClass}"` : '';
  const html = [
    '<!DOCTYPE html>',
    '<html lang="ru"><head><meta charset="utf-8">',
    `<title>${escapeHtml(title)}</title>`,
    `<style>${styles}</style>`,
    `</head><body${bodyAttr}>`,
    ...bodyParts,
    '</body></html>',
  ].join('');
  const blob = new Blob(['\ufeff', html], { type: 'text/html;charset=utf-8' });
  downloadBlob(blob, filename);
}

export function htmlTableOfContents(entries: { id: string; title: string }[]): string {
  if (!entries.length) {
    return '';
  }
  return [
    '<nav class="toc">',
    '<h2>Оглавление</h2>',
    '<ol>',
    ...entries.map(
      (entry) => `<li><a href="#${escapeHtml(entry.id)}">${escapeHtml(entry.title)}</a></li>`,
    ),
    '</ol>',
    '</nav>',
  ].join('');
}

export function htmlSection(id: string, title: string, parts: string[]): string {
  return [`<section id="${escapeHtml(id)}" class="report-section">`, `<h2>${escapeHtml(title)}</h2>`, ...parts, '</section>'].join('');
}

export function htmlHeading(level: 2 | 3 | 4, text: string): string {
  return `<h${level}>${escapeHtml(text)}</h${level}>`;
}

export function htmlParagraph(text: string): string {
  return `<p>${text}</p>`;
}

export function htmlFilterDesc(filterDesc: string): string {
  return filterDesc ? htmlParagraph(escapeHtml(filterDesc)) : '';
}

interface SimpleCountLike {
  name?: string;
  status?: string;
  project?: string;
  count?: number;
  total?: number;
}

function simpleCountName(row: SimpleCountLike): string {
  return row.name ?? row.status ?? row.project ?? '';
}

function simpleCountValue(row: SimpleCountLike): number {
  return row.count ?? row.total ?? 0;
}

export function buildSimpleCountTable(rows: SimpleCountLike[], nameCol: string): string {
  const parts = [
    '<table>',
    '<thead><tr>',
    `<th>${escapeHtml(nameCol)}</th>`,
    '<th>Кол-во</th>',
    '</tr></thead>',
    '<tbody>',
  ];

  if (!rows.length) {
    parts.push('<tr><td colspan="2">Нет данных.</td></tr>');
  } else {
    rows.forEach((row) => {
      parts.push(
        '<tr>',
        `<td>${escapeHtml(simpleCountName(row))}</td>`,
        `<td>${simpleCountValue(row)}</td>`,
        '</tr>',
      );
    });
  }

  parts.push('</tbody></table>');
  return parts.join('');
}

export function buildCrossTabTable(rows: CrossTabRow[], keyField: string): string {
  const parts = [
    '<table>',
    '<thead><tr>',
    `<th>${escapeHtml(keyField)}</th>`,
    '<th>Кол-во</th>',
    '</tr></thead>',
    '<tbody>',
  ];

  if (!rows.length) {
    parts.push('<tr><td colspan="2">Нет данных.</td></tr>');
  } else {
    rows.forEach((row) => {
      const key = row.name ?? row.status ?? '';
      parts.push('<tr>', `<td>${escapeHtml(key)}</td>`, `<td>${row.total}</td>`, '</tr>');
      (row.projects || []).forEach((project) => {
        parts.push(
          '<tr class="nested">',
          `<td>${escapeHtml(project.project)}</td>`,
          `<td>${project.count}</td>`,
          '</tr>',
        );
      });
    });
  }

  parts.push('</tbody></table>');
  return parts.join('');
}

export interface StatusStatsTableOptions {
  rowHeader: string;
  showTotal?: boolean;
  stale2wByProject?: Record<string, { count: number; task_ids: number[] }>;
  stale1mByProject?: Record<string, { count: number; task_ids: number[] }>;
}

export function buildStatusStatsTable(rows: StatusStatsRow[], options: StatusStatsTableOptions): string {
  const columns = MANAGER_STATUS_COLUMNS;
  const showTotal = options.showTotal ?? true;
  const stale2wByProject = options.stale2wByProject;
  const stale1mByProject = options.stale1mByProject;

  const columnTotals: Record<string, number> = {};
  let grandTotal = 0;
  let stale2wTotal = 0;
  let stale1mTotal = 0;

  columns.forEach((c) => {
    columnTotals[c.id] = 0;
  });

  rows.forEach((row) => {
    columns.forEach((c) => {
      columnTotals[c.id] += row.counts[c.id] || 0;
    });
    grandTotal += row.total;
    if (stale2wByProject) {
      stale2wTotal += stale2wByProject[row.name]?.count ?? 0;
    }
    if (stale1mByProject) {
      stale1mTotal += stale1mByProject[row.name]?.count ?? 0;
    }
  });

  const parts = [
    '<table>',
    '<thead><tr>',
    `<th>${escapeHtml(options.rowHeader)}</th>`,
    ...columns.map((c) => `<th title="${escapeHtml(c.label)}">${escapeHtml(c.short)}</th>`),
  ];

  if (stale2wByProject) {
    parts.push('<th>&gt;2 нед.</th>');
  }
  if (stale1mByProject) {
    parts.push('<th>&gt;1 мес.</th>');
  }
  if (showTotal) {
    parts.push('<th>Σ</th>');
  }
  parts.push('</tr></thead><tbody>');

  if (!rows.length) {
    const colspan =
      1 + columns.length + (stale2wByProject ? 1 : 0) + (stale1mByProject ? 1 : 0) + (showTotal ? 1 : 0);
    parts.push(`<tr><td colspan="${colspan}">Нет данных.</td></tr>`);
  } else {
    rows.forEach((row) => {
      parts.push('<tr>', `<td>${escapeHtml(row.name)}</td>`);
      columns.forEach((c) => {
        parts.push(`<td>${row.counts[c.id] || 0}</td>`);
      });
      if (stale2wByProject) {
        parts.push(`<td>${stale2wByProject[row.name]?.count ?? 0}</td>`);
      }
      if (stale1mByProject) {
        parts.push(`<td>${stale1mByProject[row.name]?.count ?? 0}</td>`);
      }
      if (showTotal) {
        parts.push(`<td><strong>${row.total}</strong></td>`);
      }
      parts.push('</tr>');
    });

    parts.push('<tr class="totals-row">', '<td>Итого</td>');
    columns.forEach((c) => {
      parts.push(`<td>${columnTotals[c.id]}</td>`);
    });
    if (stale2wByProject) {
      parts.push(`<td>${stale2wTotal}</td>`);
    }
    if (stale1mByProject) {
      parts.push(`<td>${stale1mTotal}</td>`);
    }
    if (showTotal) {
      parts.push(`<td>${grandTotal}</td>`);
    }
    parts.push('</tr>');
  }

  parts.push('</tbody></table>');
  return parts.join('');
}

type SummaryCountKey =
  | 'no_developer'
  | 'no_technologist'
  | 'no_tester'
  | 'debt_blocked'
  | 'violations_hierarchy'
  | 'regressions';

const MANAGER_METRIC_DEFS: {
  key: SummaryCountKey;
  idKey: `${SummaryCountKey}_ids`;
  periodKey?: `${Exclude<SummaryCountKey, 'regressions'>}_period`;
  periodIdKey?: `${Exclude<SummaryCountKey, 'regressions'>}_period_ids`;
  label: string;
}[] = [
  {
    key: 'no_developer',
    idKey: 'no_developer_ids',
    periodKey: 'no_developer_period',
    periodIdKey: 'no_developer_period_ids',
    label: 'Без разработчика',
  },
  {
    key: 'no_technologist',
    idKey: 'no_technologist_ids',
    periodKey: 'no_technologist_period',
    periodIdKey: 'no_technologist_period_ids',
    label: 'Без технолога',
  },
  {
    key: 'no_tester',
    idKey: 'no_tester_ids',
    periodKey: 'no_tester_period',
    periodIdKey: 'no_tester_period_ids',
    label: 'Без тестировщика',
  },
  {
    key: 'debt_blocked',
    idKey: 'debt_blocked_ids',
    periodKey: 'debt_blocked_period',
    periodIdKey: 'debt_blocked_period_ids',
    label: 'Тех. долг / стоп',
  },
  {
    key: 'violations_hierarchy',
    idKey: 'violations_hierarchy_ids',
    periodKey: 'violations_hierarchy_period',
    periodIdKey: 'violations_hierarchy_period_ids',
    label: 'Нарушение иерархии',
  },
  { key: 'regressions', idKey: 'regressions_ids', label: 'Регрессия' },
];

function diffMetricIds(
  currentIds: number[],
  previousIds: number[] | undefined,
): { added: number; removed: number; delta: number } {
  if (!previousIds) {
    return { added: 0, removed: 0, delta: 0 };
  }
  const current = new Set(currentIds);
  const previous = new Set(previousIds);
  const added = [...current].filter((id) => !previous.has(id)).length;
  const removed = [...previous].filter((id) => !current.has(id)).length;
  return { added, removed, delta: added - removed };
}

function managerMetricDelta(
  currentIds: number[],
  previousIds: number[] | undefined,
  showDelta: boolean,
): string {
  if (!showDelta || !previousIds) {
    return '—';
  }
  const { added, removed, delta } = diffMetricIds(currentIds, previousIds);
  if (delta === 0) {
    return '0';
  }
  const arrow = delta > 0 ? '↑' : '↓';
  const signed = delta > 0 ? `+${delta}` : `−${Math.abs(delta)}`;
  const detail: string[] = [];
  if (added > 0) {
    detail.push(`+${added} вошло`);
  }
  if (removed > 0) {
    detail.push(`−${removed} вышло`);
  }
  const suffix = detail.length ? ` (${detail.join(', ')})` : '';
  return `${arrow} ${signed}${suffix}`;
}

export function buildManagerMetricsTable(
  summary: ManagerReportSummary,
  previous: ManagerReportSummaryPrevious | null | undefined,
  showDelta: boolean,
  showPeriodCreated: boolean,
  deltaColumnLabel = 'Δ за 7 дней',
): string {
  const parts = [
    '<table>',
    '<thead><tr>',
    '<th>Метрика</th>',
    '<th>Всего</th>',
    showPeriodCreated ? '<th>Создано новых задач</th>' : '',
    showDelta ? `<th>${escapeHtml(deltaColumnLabel)}</th>` : '',
    '</tr></thead><tbody>',
  ].filter(Boolean);

  MANAGER_METRIC_DEFS.forEach((def) => {
    const count = summary[def.idKey].length;
    const periodCount =
      showPeriodCreated && def.periodIdKey ? (summary[def.periodIdKey]?.length ?? 0) : null;
    const delta = managerMetricDelta(summary[def.idKey], previous?.[def.idKey], showDelta);

    parts.push(
      '<tr>',
      `<td>${escapeHtml(def.label)}</td>`,
      `<td>${count}</td>`,
      showPeriodCreated ? `<td>${periodCount ?? '—'}</td>` : '',
      showDelta ? `<td>${escapeHtml(delta)}</td>` : '',
      '</tr>',
    );
  });

  parts.push('</tbody></table>');
  return parts.join('');
}

export function buildRatingTable(rows: RatingRow[]): string {
  const parts = [
    '<table>',
    '<thead><tr>',
    '<th>#</th>',
    '<th>ФИО</th>',
    '<th>Рейтинг</th>',
    '<th>Задач</th>',
    '<th>Завершено</th>',
    '<th>В работе</th>',
    '<th>% завершения</th>',
    '<th>Ср. прогресс</th>',
    '</tr></thead><tbody>',
  ];

  if (!rows.length) {
    parts.push('<tr><td colspan="8">Нет данных.</td></tr>');
  } else {
    rows.forEach((row) => {
      parts.push(
        '<tr>',
        `<td>${row.rank}</td>`,
        `<td>${escapeHtml(row.name)}</td>`,
        `<td><strong>${row.score}</strong></td>`,
        `<td>${row.total}</td>`,
        `<td>${row.completed}</td>`,
        `<td>${row.in_progress}</td>`,
        `<td>${row.completion_rate}%</td>`,
        `<td>${row.avg_progress}%</td>`,
        '</tr>',
      );
    });
  }

  parts.push('</tbody></table>');
  return parts.join('');
}

type BucketKey = 'planned' | 'in_progress' | 'done';

const EXECUTOR_BUCKETS: { key: BucketKey; short: string; label: string }[] = [
  { key: 'planned', short: 'Запл.', label: 'Запланировано' },
  { key: 'in_progress', short: 'В раб.', label: 'В работе' },
  { key: 'done', short: 'Вып.', label: 'Выполнено' },
];

function executorBucketCount(row: ExecutorRow | ExecutorProjectRow, key: BucketKey): number {
  return row.buckets[key].count;
}

function executorComputeTotals(rows: ExecutorRow[]): Record<BucketKey, number> {
  const unique: Record<BucketKey, Set<number>> = {
    planned: new Set(),
    in_progress: new Set(),
    done: new Set(),
  };
  rows.forEach((row) => {
    EXECUTOR_BUCKETS.forEach((bucket) => {
      row.buckets[bucket.key].task_ids.forEach((id) => unique[bucket.key].add(id));
    });
  });
  return {
    planned: unique.planned.size,
    in_progress: unique.in_progress.size,
    done: unique.done.size,
  };
}

export function buildExecutorTreeTable(rows: ExecutorRow[]): string {
  const parts = [
    '<table>',
    '<thead><tr>',
    '<th>Исполнитель / проект</th>',
    '<th>Роли</th>',
    ...EXECUTOR_BUCKETS.map((b) => `<th title="${escapeHtml(b.label)}">${escapeHtml(b.short)}</th>`),
    '</tr></thead><tbody>',
  ];

  if (!rows.length) {
    parts.push('<tr><td colspan="5">Нет данных.</td></tr>');
  } else {
    rows.forEach((row) => {
      parts.push(
        '<tr>',
        `<td>${escapeHtml(row.name)}</td>`,
        `<td>${escapeHtml(row.roles)}</td>`,
        ...EXECUTOR_BUCKETS.map((b) => `<td>${executorBucketCount(row, b.key)}</td>`),
        '</tr>',
      );
      (row.projects || []).forEach((project) => {
        parts.push(
          '<tr class="nested">',
          `<td>${escapeHtml(project.project)}</td>`,
          '<td></td>',
          ...EXECUTOR_BUCKETS.map((b) => `<td>${executorBucketCount(project, b.key)}</td>`),
          '</tr>',
        );
      });
    });

    const totals = executorComputeTotals(rows);
    parts.push(
      '<tr class="totals-row">',
      '<td>Итого</td>',
      '<td></td>',
      ...EXECUTOR_BUCKETS.map((b) => `<td>${totals[b.key]}</td>`),
      '</tr>',
    );
  }

  parts.push('</tbody></table>');
  return parts.join('');
}

export function buildCountRowsFromUnassigned(
  rows: { project: string; count: number; task_ids: number[] }[],
): SimpleCountLike[] {
  return rows.map((row) => ({ project: row.project, count: row.count }));
}
