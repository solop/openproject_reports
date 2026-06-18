import { Injectable, signal } from '@angular/core';
import { ModalMode } from '../models/report.models';

export interface TaskDetailStackEntry {
  taskId: number;
  title: string;
}

export type TaskMetricChange = 'added' | 'removed';

@Injectable({ providedIn: 'root' })
export class ModalService {
  readonly open = signal(false);
  readonly mode = signal<ModalMode>('tasks');
  readonly title = signal('Список задач');
  readonly taskIds = signal<number[]>([]);
  readonly taskMetricChanges = signal<Map<number, TaskMetricChange> | null>(null);
  readonly directoryKind = signal<string | null>(null);
  readonly taskDetailId = signal<number | null>(null);
  readonly backTaskIds = signal<number[]>([]);
  readonly backTitle = signal('Список задач');
  readonly detailStack = signal<TaskDetailStackEntry[]>([]);
  readonly searchQuery = signal('');

  openTasks(
    title: string,
    ids: number[],
    metricChanges?: Map<number, TaskMetricChange>,
    options?: { appendCount?: boolean },
  ): void {
    this.mode.set('tasks');
    const appendCount = options?.appendCount !== false;
    this.title.set(appendCount ? `${title} (${ids.length})` : title);
    this.taskIds.set(ids);
    this.taskMetricChanges.set(metricChanges ?? null);
    this.directoryKind.set(null);
    this.taskDetailId.set(null);
    this.detailStack.set([]);
    this.searchQuery.set('');
    this.open.set(true);
  }

  openMetricDelta(
    title: string,
    addedIds: number[],
    removedIds: number[],
  ): void {
    const changes = new Map<number, TaskMetricChange>();
    addedIds.forEach((id) => changes.set(id, 'added'));
    removedIds.forEach((id) => changes.set(id, 'removed'));
    const ids = [...addedIds, ...removedIds];
    this.openTasks(title, ids, changes, { appendCount: false });
  }

  openDirectory(kind: string, title: string, count: number): void {
    this.mode.set('directory');
    this.title.set(`${title} (${count})`);
    this.directoryKind.set(kind);
    this.taskIds.set([]);
    this.taskDetailId.set(null);
    this.detailStack.set([]);
    this.searchQuery.set('');
    this.open.set(true);
  }

  openTaskDetail(
    taskId: number,
    backTaskIds: number[] = [],
    backTitle = 'Список задач',
    fromDetail = false,
  ): void {
    const currentMode = this.mode();
    const currentTaskId = this.taskDetailId();

    if (fromDetail && currentMode === 'task-detail' && currentTaskId != null) {
      this.detailStack.update((stack) => [
        ...stack,
        { taskId: currentTaskId, title: this.title() },
      ]);
    } else if (currentMode === 'tasks') {
      this.detailStack.set([]);
      this.backTaskIds.set(backTaskIds);
      this.backTitle.set(backTitle);
    }

    this.mode.set('task-detail');
    this.taskDetailId.set(taskId);
    this.title.set(`Задача #${taskId}`);
    this.searchQuery.set('');
    this.open.set(true);
  }

  goBackFromDetail(): void {
    const stack = this.detailStack();
    if (stack.length > 0) {
      const previous = stack[stack.length - 1];
      this.detailStack.set(stack.slice(0, -1));
      this.mode.set('task-detail');
      this.taskDetailId.set(previous.taskId);
      this.title.set(previous.title);
      this.searchQuery.set('');
      return;
    }

    this.openTasks(this.backTitle(), this.backTaskIds());
  }

  close(): void {
    this.open.set(false);
    this.taskDetailId.set(null);
    this.detailStack.set([]);
    this.taskMetricChanges.set(null);
  }
}
