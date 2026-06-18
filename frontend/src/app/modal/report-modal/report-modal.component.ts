import { Component, effect, HostListener, inject, signal } from '@angular/core';
import { ModalService, TaskMetricChange } from '../../core/services/modal.service';
import { ReportDataService } from '../../core/services/report-data.service';
import { ReportFilterService } from '../../core/services/report-filter.service';
import { StatusBadgeComponent } from '../../shared/status-badge/status-badge.component';
import { ProgressBarComponent } from '../../shared/progress-bar/progress-bar.component';
import { TaskCountLinkComponent } from '../../shared/task-count-link/task-count-link.component';
import {
  ReportTask,
  StatusHistoryEntry,
  TaskActivity,
} from '../../core/models/report.models';
import {
  buildAncestorChain,
  buildUniquePeopleList,
  countActivityLines,
} from '../../core/utils/report.utils';
import {
  computeStatusDwellTimes,
  formatDuration,
  formatStatusDwellTooltip,
  statusDwellColorClass,
  StatusDwellRow,
} from '../../core/utils/status-analytics.utils';

type TaskMainTab = 'main' | 'children' | 'history' | 'analytics' | 'json';
type DetailTab = 'status' | 'full';

interface DirectoryRow {
  name: string;
  count: number;
  task_ids: number[];
}

interface FullHistoryRow {
  date: string;
  user: string;
  comment: string;
  field: string;
  from: string;
  to: string;
}

@Component({
  selector: 'app-report-modal',
  standalone: true,
  imports: [StatusBadgeComponent, ProgressBarComponent, TaskCountLinkComponent],
  templateUrl: './report-modal.component.html',
})
export class ReportModalComponent {
  readonly modal = inject(ModalService);
  readonly data = inject(ReportDataService);
  readonly filter = inject(ReportFilterService);

  readonly taskMainTab = signal<TaskMainTab>('main');
  readonly detailTab = signal<DetailTab>('status');
  readonly detailLoading = signal(false);
  readonly detailError = signal<string | null>(null);
  readonly statusHistory = signal<StatusHistoryEntry[]>([]);
  readonly activities = signal<TaskActivity[]>([]);
  readonly jsonData = signal<unknown | null>(null);
  readonly jsonLoading = signal(false);
  readonly jsonError = signal<string | null>(null);
  readonly jsonLoadedTaskId = signal<number | null>(null);
  readonly copyLabel = signal('Копировать JSON');

  private detailLoadedTaskId: number | null = null;

  constructor() {
    effect(() => {
      const open = this.modal.open();
      const mode = this.modal.mode();
      const taskId = this.modal.taskDetailId();
      if (open) {
        if (mode === 'tasks' && this.modal.taskIds().length) {
          void this.data.ensureTasksInMap(this.modal.taskIds());
        } else if (mode === 'directory') {
          void this.data.ensureTasks();
        } else if (mode === 'task-detail' && taskId) {
          void this.data.ensureTasksInMap([taskId]);
        }
      }
      if (mode === 'task-detail' && taskId) {
        void this.loadTaskDetail(taskId);
      } else if (mode !== 'task-detail') {
        this.resetDetailState();
      }
    });
  }

  readonly directoryLabels: Record<string, string> = {
    projects: 'Проект',
    statuses: 'Статус',
    developers: 'Разработчик',
    technologists: 'Технолог',
    testers: 'Тестировщик',
  };

  @HostListener('document:keydown.escape')
  onEscape(): void {
    if (!this.modal.open()) return;
    if (this.modal.mode() === 'task-detail') {
      this.goBack();
      return;
    }
    this.modal.close();
  }

  onOverlayClick(event: MouseEvent): void {
    if ((event.target as HTMLElement).id === 'modal-overlay') {
      this.modal.close();
    }
  }

  onSearchInput(event: Event): void {
    this.modal.searchQuery.set((event.target as HTMLInputElement).value);
  }

  close(): void {
    this.modal.close();
  }

  goBack(): void {
    if (this.modal.mode() !== 'task-detail') return;
    this.modal.goBackFromDetail();
    this.resetDetailState();
  }

  backButtonTitle(): string {
    return this.modal.detailStack().length > 0 ? 'Назад к предыдущей задаче' : 'Назад к списку';
  }

  openTaskDetail(taskId: number): void {
    if (this.modal.mode() === 'tasks') {
      const backIds = this.modal.taskIds();
      const backTitle = this.modal.title().replace(/\s*\(\d+\)$/, '');
      this.modal.openTaskDetail(taskId, backIds, backTitle);
      return;
    }
    this.modal.openTaskDetail(taskId, [], '', true);
  }

  setTaskMainTab(tab: TaskMainTab): void {
    this.taskMainTab.set(tab);
    const taskId = this.modal.taskDetailId();
    if (tab === 'json' && taskId && this.jsonLoadedTaskId() !== taskId) {
      void this.loadJsonTab(taskId);
    }
  }

  setDetailTab(tab: DetailTab): void {
    this.detailTab.set(tab);
  }

  hasMetricChanges(): boolean {
    return (this.modal.taskMetricChanges()?.size ?? 0) > 0;
  }

  taskMetricChange(taskId: number): TaskMetricChange | null {
    return this.modal.taskMetricChanges()?.get(taskId) ?? null;
  }

  metricChangeLabel(change: TaskMetricChange): string {
    return change === 'added' ? 'вошла' : 'вышла';
  }

  filteredTasks(): ReportTask[] {
    const ids = this.modal.taskIds();
    const q = this.modal.searchQuery().trim().toLowerCase();
    const map = this.data.taskMap();
    return ids
      .map((id) => map[id])
      .filter((t): t is ReportTask => !!t)
      .filter((t) => {
        if (!q) return true;
        const hay = [
          t.id, t.project, t.subject, t.status, t.author,
          t.developer, t.technologist, t.tester,
          t.created, t.updated, t.last_status_changed,
        ].join(' ').toLowerCase();
        return hay.includes(q);
      });
  }

  directoryRows(): DirectoryRow[] {
    const kind = this.modal.directoryKind();
    if (!kind) return [];
    const meta = this.data.reportMeta();
    const tasks = this.filter.getFilteredTasks();
    if (kind === 'projects') return meta.by_project ?? [];
    if (kind === 'statuses') return meta.by_status ?? [];
    if (kind === 'developers') return buildUniquePeopleList(tasks, 'developer', false);
    if (kind === 'technologists') return buildUniquePeopleList(tasks, 'technologist', true);
    if (kind === 'testers') return buildUniquePeopleList(tasks, 'tester', true);
    return [];
  }

  filteredDirectoryRows(): DirectoryRow[] {
    const q = this.modal.searchQuery().trim().toLowerCase();
    return this.directoryRows().filter((r) => !q || r.name.toLowerCase().includes(q));
  }

  directoryColumnLabel(): string {
    const kind = this.modal.directoryKind();
    return (kind && this.directoryLabels[kind]) || 'Название';
  }

  currentTask(): ReportTask | null {
    const id = this.modal.taskDetailId();
    return id ? this.data.taskMap()[id] ?? null : null;
  }

  ancestorChain(): { id: number; type: string; subject: string }[] {
    const task = this.currentTask();
    if (!task) return [];
    return buildAncestorChain(task, this.data.taskMap());
  }

  childTasks(): ReportTask[] {
    const id = this.modal.taskDetailId();
    if (!id) return [];
    return Object.values(this.data.taskMap())
      .filter((t) => t.parent_id === id)
      .sort((a, b) => a.id - b.id);
  }

  fullHistoryLineCount(): number {
    return countActivityLines(this.activities());
  }

  fullHistoryRows(): FullHistoryRow[] {
    const rows: FullHistoryRow[] = [];
    this.activities().forEach((act) => {
      const comment = (act.comment || '').trim();
      const lines = act.lines?.length
        ? act.lines
        : comment ? [{ field: 'Комментарий', from: '—', to: comment }] : [];
      lines.forEach((line, idx) => {
        rows.push({
          date: idx === 0 ? act.changed_at_display : '',
          user: idx === 0 ? (act.user || '—') : '',
          comment: idx === 0 ? comment : '',
          field: line.field,
          from: line.from,
          to: line.to,
        });
      });
    });
    return rows;
  }

  statusDwellRows(): StatusDwellRow[] {
    const task = this.currentTask();
    if (!task) return [];
    return computeStatusDwellTimes(task, this.statusHistory());
  }

  statusDwellColor(status: string, index: number): string {
    return statusDwellColorClass(status, index);
  }

  formatStatusDuration(ms: number): string {
    return formatDuration(ms);
  }

  formatStatusShare(share: number): string {
    return `${share.toFixed(1).replace('.0', '')}%`;
  }

  statusDwellTooltip(row: StatusDwellRow): string {
    return formatStatusDwellTooltip(row);
  }

  jsonText(): string {
    const data = this.jsonData();
    return data ? JSON.stringify(data, null, 2) : '';
  }

  jsonSizeKb(): string {
    const text = this.jsonText();
    if (!text) return '0';
    return (new Blob([text]).size / 1024).toFixed(1);
  }

  async copyJson(): Promise<void> {
    try {
      await navigator.clipboard.writeText(this.jsonText());
      this.copyLabel.set('Скопировано');
      setTimeout(() => this.copyLabel.set('Копировать JSON'), 2000);
    } catch {
      this.copyLabel.set('Ошибка копирования');
    }
  }

  private resetDetailState(): void {
    this.taskMainTab.set('main');
    this.detailTab.set('status');
    this.detailLoading.set(false);
    this.detailError.set(null);
    this.statusHistory.set([]);
    this.activities.set([]);
    this.jsonData.set(null);
    this.jsonLoading.set(false);
    this.jsonError.set(null);
    this.jsonLoadedTaskId.set(null);
    this.detailLoadedTaskId = null;
  }

  private async loadTaskDetail(taskId: number): Promise<void> {
    if (this.detailLoadedTaskId === taskId) return;
    this.detailLoadedTaskId = taskId;
    this.detailLoading.set(true);
    this.detailError.set(null);
    this.taskMainTab.set('main');
    this.detailTab.set('status');
    this.jsonLoadedTaskId.set(null);
    this.jsonData.set(null);

    try {
      const [, , historyMap, activitiesMap] = await Promise.all([
        this.data.ensureTasksInMap([taskId]),
        this.data.ensureChildTasksInMap(taskId),
        this.data.fetchStatusHistoryForTasks([taskId]),
        this.data.fetchTaskActivitiesForTasks([taskId]),
      ]);
      this.statusHistory.set(historyMap[String(taskId)] || historyMap[taskId as unknown as string] || []);
      this.activities.set(activitiesMap[String(taskId)] || activitiesMap[taskId as unknown as string] || []);
    } catch (error) {
      const msg = error instanceof Error ? error.message : String(error);
      this.detailError.set(msg);
    } finally {
      this.detailLoading.set(false);
    }
  }

  private async loadJsonTab(taskId: number): Promise<void> {
    this.jsonLoading.set(true);
    this.jsonError.set(null);
    try {
      const data = await this.data.loadWorkPackageRaw(taskId);
      this.jsonData.set(data);
      this.jsonLoadedTaskId.set(taskId);
    } catch (error) {
      const msg = error instanceof Error ? error.message : String(error);
      this.jsonError.set(msg);
    } finally {
      this.jsonLoading.set(false);
    }
  }
}
