import {
  CompletedWorkExecutorRow,
  CompletedWorkReport,
  ReportTask,
  StatusHistoryEntry,
} from '../models/report.models';
import { comparePersonsBySurname } from './report.utils';

const ROLE_TECHNOLOG = 'Технолог';

const ROLE_DEVELOPER = 'Разработчик';

const ROLE_TESTER = 'Тестировщик';

const ROLE_ORDER = [ROLE_TECHNOLOG, ROLE_DEVELOPER, ROLE_TESTER] as const;



function splitPeople(field: string | undefined): string[] {

  if (!field || field === '—') return [];

  return field

    .split(/[,;]\s*/)

    .map((s) => s.trim())

    .filter(Boolean);

}



function getTaskHistory(

  taskId: number,

  history: Record<string, StatusHistoryEntry[]>,

): StatusHistoryEntry[] {

  return history[String(taskId)] ?? [];

}



function taskReachedStatus(

  taskId: number,

  status: string,

  history: Record<string, StatusHistoryEntry[]>,

): boolean {

  return getTaskHistory(taskId, history).some((h) => h.to_status === status);

}



function taskHadTransition(

  taskId: number,

  fromStatus: string,

  toStatus: string,

  history: Record<string, StatusHistoryEntry[]>,

): boolean {

  return getTaskHistory(taskId, history).some(

    (h) => h.from_status === fromStatus && h.to_status === toStatus,

  );

}



function classifyTaskForRole(

  task: ReportTask,

  role: string,

  history: Record<string, StatusHistoryEntry[]>,

): string | null {

  const status = task.status;

  const tid = task.id;

  if (role === ROLE_TECHNOLOG) {

    if (status === 'Новая') return 'planned';

    if (status === 'Подготовка требований') return 'in_progress';

    if (taskReachedStatus(tid, 'Требования определены', history) && status !== 'Подготовка требований') {

      return 'done';

    }

    return null;

  }

  if (role === ROLE_DEVELOPER) {

    if (status === 'Запланирована к реализации') return 'planned';

    if (status === 'В разработке') return 'in_progress';

    if (

      taskReachedStatus(tid, 'Разработка завершена', history) &&

      status !== 'В разработке' &&

      status !== 'Приостановлена (разработка)'

    ) {

      return 'done';

    }

    return null;

  }

  if (role === ROLE_TESTER) {
    if (status === 'Разработка завершена') return 'planned';
    if (status === 'На проверке') return 'in_progress';
    if (status === 'Выполнена') return 'done';
    if (
      taskReachedStatus(tid, 'Выполнена', history) ||
      taskHadTransition(tid, 'На проверке', 'В разработке', history)
    ) {
      return 'done';
    }
    return null;
  }

  return null;

}



function getTaskRoleAssignments(task: ReportTask): { role: string; person: string }[] {

  const assignments: { role: string; person: string }[] = [];

  if (task.developer !== '—') {

    assignments.push({ role: ROLE_DEVELOPER, person: task.developer });

  }

  for (const person of splitPeople(task.technologist)) {

    assignments.push({ role: ROLE_TECHNOLOG, person });

  }

  for (const person of splitPeople(task.tester)) {

    assignments.push({ role: ROLE_TESTER, person });

  }

  return assignments;

}



export function buildCompletedWorkByExecutor(

  tasks: ReportTask[],

  history: Record<string, StatusHistoryEntry[]>,

): CompletedWorkReport {

  const byRole: CompletedWorkReport['by_role'] = {};



  for (const role of ROLE_ORDER) {

    const byPerson = new Map<string, Map<string, { id: number; subject: string }[]>>();

    const allTaskIds = new Set<number>();



    for (const task of tasks) {

      const seen = new Set<string>();

      for (const assignment of getTaskRoleAssignments(task)) {

        if (assignment.role !== role) continue;

        const dedupe = `${assignment.person}|${role}`;

        if (seen.has(dedupe)) continue;

        seen.add(dedupe);

        if (classifyTaskForRole(task, role, history) !== 'done') continue;



        allTaskIds.add(task.id);

        const project = task.project || '—';

        if (!byPerson.has(assignment.person)) {

          byPerson.set(assignment.person, new Map());

        }

        const projectMap = byPerson.get(assignment.person)!;

        if (!projectMap.has(project)) {

          projectMap.set(project, []);

        }

        const items = projectMap.get(project)!;

        if (items.some((item) => item.id === task.id)) continue;

        items.push({ id: task.id, subject: task.subject });

      }

    }



    const rows: CompletedWorkExecutorRow[] = [];

    for (const [name, projectMap] of byPerson.entries()) {

      const projects: CompletedWorkExecutorRow['projects'] = [];

      const taskIds: number[] = [];

      for (const [project, items] of [...projectMap.entries()].sort(([a], [b]) => a.localeCompare(b, 'ru'))) {

        const sortedItems = [...items].sort((a, b) => a.subject.localeCompare(b.subject, 'ru'));

        const ids = sortedItems.map((item) => item.id);

        taskIds.push(...ids);

        projects.push({ project, items: sortedItems, task_ids: ids });

      }

      rows.push({

        name,

        projects,

        totalTasks: taskIds.length,

        task_ids: [...new Set(taskIds)].sort((a, b) => a - b),

      });

    }

    rows.sort((a, b) => comparePersonsBySurname(a.name, b.name));
    byRole[role] = { total: allTaskIds.size, rows };

  }



  const total = new Set<number>();

  for (const role of ROLE_ORDER) {

    for (const row of byRole[role]?.rows ?? []) {

      row.task_ids.forEach((id) => total.add(id));

    }

  }



  return { total: total.size, by_role: byRole };
}

