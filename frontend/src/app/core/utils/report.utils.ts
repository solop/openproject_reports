import { CountRow, ReportMeta, ReportTask } from '../models/report.models';

function splitPeople(value: string | undefined): string[] {
  if (!value || value === '—') return [];
  return value.split(',').map((p) => p.trim()).filter(Boolean);
}

export function statusBadgeClass(status: string): string {
  if (['Выполнена', 'Разработка завершена'].includes(status)) return 'badge-green';
  if (['В разработке', 'На проверке'].includes(status)) return 'badge-blue';
  if (status.includes('Приостановлена') || status.includes('Заблокирована')) return 'badge-red';
  if (status === 'Новая') return 'badge-yellow';
  return 'badge-blue';
}

export function toInputDate(d: Date): string {
  const y = d.getFullYear();
  const m = String(d.getMonth() + 1).padStart(2, '0');
  const day = String(d.getDate()).padStart(2, '0');
  return `${y}-${m}-${day}`;
}

export function formatRuDate(d: Date): string {
  const day = String(d.getDate()).padStart(2, '0');
  const m = String(d.getMonth() + 1).padStart(2, '0');
  return `${day}.${m}.${d.getFullYear()}`;
}

export function parseInputDateStart(s: string): Date {
  const [y, m, d] = s.split('-').map(Number);
  return new Date(y, m - 1, d, 0, 0, 0, 0);
}

export function parseInputDateEnd(s: string): Date {
  const [y, m, d] = s.split('-').map(Number);
  return new Date(y, m - 1, d, 23, 59, 59, 999);
}

function getDefaultDaysRange(days: number): { from: Date; to: Date } {
  const now = new Date();
  const from = new Date(now.getFullYear(), now.getMonth(), now.getDate());
  from.setDate(from.getDate() - days);
  return { from, to: now };
}

function getMonthPresetRange(preset: string): { from: Date; to: Date } {
  const now = new Date();
  if (preset === 'month-current') {
    return { from: new Date(now.getFullYear(), now.getMonth(), 1), to: now };
  }
  if (preset === 'month-prev') {
    return {
      from: new Date(now.getFullYear(), now.getMonth() - 1, 1),
      to: new Date(now.getFullYear(), now.getMonth(), 0, 23, 59, 59, 999),
    };
  }
  return getDefaultDaysRange(30);
}

export function getPresetRange(preset: string): { from: Date; to: Date } {
  if (preset === 'month-current' || preset === 'month-prev') return getMonthPresetRange(preset);
  return getDefaultDaysRange(Number(preset));
}

export function summaryTypeTabId(taskType: string | null): string {
  if (!taskType) return 'all';
  if (taskType === 'Функц. задача') return 'functional';
  if (taskType === 'Задача') return 'task';
  if (taskType === 'Запрос DevOps') return 'devops';
  return 'error';
}

export function statusStatsGroupFieldKey(groupField: string): string {
  if (groupField === 'project_team') return 'by_project_team';
  if (groupField === 'author') return 'by_author';
  return 'by_project';
}

/** Сравнение ФИО по фамилии (последнее слово), затем по полному имени. */
export function comparePersonsBySurname(a: string, b: string): number {
  const surname = (name: string) => {
    const parts = name.trim().split(/\s+/).filter(Boolean);
    return parts.length ? parts[parts.length - 1] : name;
  };
  const bySurname = surname(a).localeCompare(surname(b), 'ru');
  if (bySurname !== 0) return bySurname;
  return a.localeCompare(b, 'ru');
}

export function buildUniquePeopleList(
  tasks: ReportTask[],
  field: keyof ReportTask,
  splitMulti: boolean,
): { name: string; count: number; task_ids: number[] }[] {
  const counts: Record<string, { name: string; count: number; task_ids: number[] }> = {};
  tasks.forEach((task) => {
    const raw = task[field] as string;
    if (raw === '—') return;
    const people = splitMulti ? splitPeople(raw) : [raw];
    people.forEach((name) => {
      if (!counts[name]) counts[name] = { name, count: 0, task_ids: [] };
      counts[name].count++;
      counts[name].task_ids.push(task.id);
    });
  });
  return Object.values(counts).sort((a, b) => b.count - a.count || a.name.localeCompare(b.name, 'ru'));
}

export function buildAncestorChain(
  task: ReportTask,
  taskMap: Record<number, ReportTask>,
): { id: number; type: string; subject: string }[] {
  if (task.ancestors?.length) return task.ancestors;
  const chain: { id: number; type: string; subject: string }[] = [];
  const seen = new Set<number>();
  let current: ReportTask | undefined = task;
  while (current?.parent_id && !seen.has(current.parent_id)) {
    seen.add(current.parent_id);
    const parent: ReportTask | undefined = taskMap[current.parent_id];
    if (parent) {
      chain.unshift({ id: parent.id, type: parent.type || '—', subject: parent.subject || '—' });
      current = parent;
    } else {
      chain.unshift({
        id: current.parent_id,
        type: '—',
        subject: current.parent_subject && current.parent_subject !== '—' ? current.parent_subject : '—',
      });
      break;
    }
  }
  return chain;
}

export function countActivityLines(activities: { lines?: unknown[] }[]): number {
  return activities.reduce((sum, act) => sum + (act.lines?.length || 0), 0);
}

function countByField(tasks: ReportTask[], field: keyof ReportTask): CountRow[] {
  const groups = new Map<string, number[]>();
  for (const task of tasks) {
    const key = String(task[field] ?? '—');
    if (!groups.has(key)) {
      groups.set(key, []);
    }
    groups.get(key)!.push(task.id);
  }
  return [...groups.entries()]
    .map(([name, task_ids]) => ({ name, count: task_ids.length, task_ids: [...task_ids].sort((a, b) => a - b) }))
    .sort((a, b) => b.count - a.count || a.name.localeCompare(b.name, 'ru'));
}

export function computeFilterSummary(
  tasks: ReportTask[],
): Pick<
  ReportMeta,
  | 'total_tasks'
  | 'projects_count'
  | 'statuses_count'
  | 'devs_count'
  | 'techs_count'
  | 'testers_count'
  | 'in_filter_ids'
  | 'by_status'
  | 'by_project'
> {
  const devs = new Set<string>();
  const techs = new Set<string>();
  const testers = new Set<string>();
  for (const task of tasks) {
    if (task.developer && task.developer !== '—') {
      devs.add(task.developer);
    }
    splitPeople(task.technologist).forEach((name) => techs.add(name));
    splitPeople(task.tester).forEach((name) => testers.add(name));
  }
  const byProject = countByField(tasks, 'project');
  const byStatus = countByField(tasks, 'status');
  return {
    total_tasks: tasks.length,
    projects_count: byProject.length,
    statuses_count: byStatus.length,
    devs_count: devs.size,
    techs_count: techs.size,
    testers_count: testers.size,
    in_filter_ids: tasks.map((task) => task.id).sort((a, b) => a - b),
    by_status: byStatus,
    by_project: byProject,
  };
}
