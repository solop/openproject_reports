import { ReportTask, StatusHistoryEntry } from '../models/report.models';



export interface StatusDwellPeriod {

  startDisplay: string;

  endDisplay: string;

  ms: number;

  assignee: string;

  comment: string;

}



export interface StatusDwellRow {

  status: string;

  ms: number;

  share: number;

  periods: StatusDwellPeriod[];

}



const STATUS_EXCLUDED_FROM_ANALYTICS = 'Выполнена';



/** Порядок статусов в аналитике карточки задачи (без «Выполнена»). */

const STATUS_DWELL_ORDER: readonly string[] = [

  'Новая',

  'Подготовка требований',

  'Требования определены',

  'Запланирована к реализации',

  'В разработке',

  'Тех. долг',

  'Разработка завершена',

  'Приостановлена (разработка)',

  'Заблокирована (разработка)',

  'Отклонена',

  'На проверке',

];



function statusDwellOrderIndex(status: string): number {

  const exact = STATUS_DWELL_ORDER.indexOf(status);

  if (exact >= 0) return exact;

  return STATUS_DWELL_ORDER.length;

}



function sortStatusDwellRows(rows: StatusDwellRow[]): StatusDwellRow[] {

  return [...rows].sort((a, b) => {

    const orderDiff = statusDwellOrderIndex(a.status) - statusDwellOrderIndex(b.status);

    if (orderDiff !== 0) return orderDiff;

    return a.status.localeCompare(b.status, 'ru');

  });

}



function parseTimestamp(iso?: string, display?: string): number | null {

  if (iso) {

    const parsed = Date.parse(iso);

    if (!Number.isNaN(parsed)) return parsed;

  }

  if (display && display !== '—') {

    const match = display.match(/^(\d{2})\.(\d{2})\.(\d{4})(?:\s+(\d{2}):(\d{2}))?/);

    if (match) {

      const [, dd, mm, yyyy, hh = '0', min = '0'] = match;

      return new Date(+yyyy, +mm - 1, +dd, +hh, +min).getTime();

    }

  }

  return null;

}



function formatMsDisplay(ms: number): string {

  const date = new Date(ms);

  const dd = String(date.getDate()).padStart(2, '0');

  const mm = String(date.getMonth() + 1).padStart(2, '0');

  const yyyy = date.getFullYear();

  const hh = String(date.getHours()).padStart(2, '0');

  const min = String(date.getMinutes()).padStart(2, '0');

  return `${dd}.${mm}.${yyyy} ${hh}:${min}`;

}



function defaultAssignee(task: ReportTask): string {

  return task.assignee || task.developer || '—';

}



export function computeStatusDwellTimes(

  task: ReportTask,

  history: StatusHistoryEntry[],

): StatusDwellRow[] {

  const now = Date.now();

  const created = parseTimestamp(task.created_ts, task.created) ?? now;

  const createdDisplay = task.created && task.created !== '—' ? task.created : formatMsDisplay(created);



  const sorted = history

    .map((entry) => ({

      entry,

      ts: parseTimestamp(entry.changed_at_iso, entry.changed_at),

    }))

    .filter((item): item is { entry: StatusHistoryEntry; ts: number } => item.ts != null)

    .sort((a, b) => a.ts - b.ts);



  const dwell = new Map<string, number>();

  const periodsByStatus = new Map<string, StatusDwellPeriod[]>();



  const addDwell = (

    status: string,

    fromMs: number,

    toMs: number,

    startDisplay: string,

    endDisplay: string,

    assignee: string,

    comment: string,

  ): void => {

    if (status === STATUS_EXCLUDED_FROM_ANALYTICS) return;

    if (toMs <= fromMs) return;

    const key = status || '—';

    dwell.set(key, (dwell.get(key) ?? 0) + (toMs - fromMs));

    const periods = periodsByStatus.get(key) ?? [];

    periods.push({

      startDisplay,

      endDisplay,

      ms: toMs - fromMs,

      assignee: assignee || '—',

      comment: comment || '',

    });

    periodsByStatus.set(key, periods);

  };



  if (!sorted.length) {

    addDwell(

      task.status,

      created,

      now,

      createdDisplay,

      'сейчас',

      defaultAssignee(task),

      '',

    );

  } else {

    let cursor = created;

    let cursorDisplay = createdDisplay;

    for (const { entry, ts } of sorted) {

      addDwell(

        entry.from_status,

        cursor,

        ts,

        cursorDisplay,

        entry.changed_at,

        entry.assignee,

        entry.comment ?? '',

      );

      cursor = ts;

      cursorDisplay = entry.changed_at;

    }

    const last = sorted[sorted.length - 1].entry;

    addDwell(

      last.to_status,

      cursor,

      now,

      cursorDisplay,

      'сейчас',

      defaultAssignee(task),

      '',

    );

  }



  const total = Array.from(dwell.values()).reduce((sum, value) => sum + value, 0) || 1;

  return sortStatusDwellRows(

    Array.from(dwell.entries()).map(([status, ms]) => ({

      status,

      ms,

      share: (ms / total) * 100,

      periods: periodsByStatus.get(status) ?? [],

    })),

  );

}



export function formatStatusDwellTooltip(row: StatusDwellRow): string {

  const header = `${row.status}: ${formatDuration(row.ms)} · ${row.share.toFixed(1).replace('.0', '')}%`;

  const blocks = row.periods.map((period, index) => {

    const prefix = row.periods.length > 1 ? `Период ${index + 1}\n` : '';

    const commentLine = period.comment.trim() ? `\nКомментарий: ${period.comment.trim()}` : '';

    return (

      `${prefix}Исполнитель: ${period.assignee}\n` +

      `Начало: ${period.startDisplay}\n` +

      `Окончание: ${period.endDisplay}${commentLine}`

    );

  });

  return [header, ...blocks].join('\n\n');

}



export function formatDuration(ms: number): string {

  if (ms < 60_000) return '< 1 мин';



  const minutes = Math.floor(ms / 60_000);

  if (minutes < 60) return `${minutes} мин`;



  const hours = Math.floor(minutes / 60);

  const remMin = minutes % 60;

  if (hours < 24) {

    return remMin ? `${hours} ч ${remMin} мин` : `${hours} ч`;

  }



  const days = Math.floor(hours / 24);

  const remHours = hours % 24;

  if (remHours === 0) return `${days} д`;

  return `${days} д ${remHours} ч`;

}



const STATUS_DWELL_COLOR: Record<string, string> = {

  'Новая': 'status-dwell--yellow',

  'Подготовка требований': 'status-dwell--orange',

  'Требования определены': 'status-dwell--cyan',

  'Запланирована к реализации': 'status-dwell--indigo',

  'В разработке': 'status-dwell--blue',

  'Тех. долг': 'status-dwell--amber',

  'Разработка завершена': 'status-dwell--green',

  'Приостановлена (разработка)': 'status-dwell--red-soft',

  'Заблокирована (разработка)': 'status-dwell--red',

  'Отклонена': 'status-dwell--rose',

  'На проверке': 'status-dwell--violet',

  'Выполнена': 'status-dwell--green-dark',

};



const STATUS_DWELL_FALLBACK_COLORS = [

  'status-dwell--teal',

  'status-dwell--pink',

  'status-dwell--lime',

  'status-dwell--amber',

  'status-dwell--sky',

  'status-dwell--rose',

];



/** Уникальный CSS-класс цвета для статуса на шкале и в строках аналитики. */

export function statusDwellColorClass(status: string, index = 0): string {

  if (STATUS_DWELL_COLOR[status]) return STATUS_DWELL_COLOR[status];

  if (status.includes('Приостановлена')) return 'status-dwell--red-soft';

  if (status.includes('Заблокирована')) return 'status-dwell--red';

  const orderIndex = statusDwellOrderIndex(status);

  const paletteIndex = orderIndex < STATUS_DWELL_ORDER.length ? orderIndex : index;

  return STATUS_DWELL_FALLBACK_COLORS[paletteIndex % STATUS_DWELL_FALLBACK_COLORS.length];

}

