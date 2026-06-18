import { Component, Input } from '@angular/core';
import { ExecutorProjectRow, ExecutorRow, RoleBuckets } from '../../core/models/report.models';
import { TaskCountLinkComponent } from '../task-count-link/task-count-link.component';

type BucketKey = 'planned' | 'in_progress' | 'done';

interface BucketDef {
  key: BucketKey;
  label: string;
  short: string;
}

interface RoleBucketTotals {
  totals: RoleBuckets;
  grandTotal: number;
  grandIds: number[];
}

@Component({
  selector: 'app-executor-tree-table',
  standalone: true,
  imports: [TaskCountLinkComponent],
  templateUrl: './executor-tree-table.component.html',
})
export class ExecutorTreeTableComponent {
  readonly buckets: BucketDef[] = [
    { key: 'planned', label: 'Запланировано', short: 'Запл.' },
    { key: 'in_progress', label: 'В работе', short: 'В раб.' },
    { key: 'done', label: 'Выполнено', short: 'Вып.' },
  ];

  @Input({ required: true }) rows!: ExecutorRow[];
  @Input() idPrefix = 'exec-';

  readonly expanded = new Set<string>();

  subId(idx: number): string {
    return this.idPrefix + idx;
  }

  isExpanded(subId: string): boolean {
    return this.expanded.has(subId);
  }

  toggle(subId: string): void {
    if (this.expanded.has(subId)) {
      this.expanded.delete(subId);
    } else {
      this.expanded.add(subId);
    }
  }

  expandLabel(subId: string): string {
    return this.isExpanded(subId) ? '−' : '+';
  }

  hasProjects(row: ExecutorRow): boolean {
    return !!row.projects?.length;
  }

  bucketCount(row: ExecutorRow | ExecutorProjectRow, key: BucketKey): number {
    return row.buckets[key].count;
  }

  bucketTaskIds(row: ExecutorRow | ExecutorProjectRow, key: BucketKey): number[] {
    return row.buckets[key].task_ids;
  }

  projectModalTitle(executor: ExecutorRow, project: ExecutorProjectRow, bucket: BucketDef): string {
    return `${executor.name} · ${project.project} · ${bucket.label}`;
  }

  executorModalTitle(executor: ExecutorRow, bucket: BucketDef): string {
    return `${executor.name} · ${bucket.label}`;
  }

  get totals(): RoleBucketTotals {
    const totals: RoleBuckets = {
      planned: { count: 0, task_ids: [] },
      in_progress: { count: 0, task_ids: [] },
      done: { count: 0, task_ids: [] },
    };
    const grandIds = new Set<number>();
    let grandTotal = 0;

    this.rows.forEach((r) => {
      this.buckets.forEach((b) => {
        r.buckets[b.key].task_ids.forEach((id) => totals[b.key].task_ids.push(id));
      });
      r.task_ids.forEach((id) => grandIds.add(id));
      grandTotal += r.total;
    });

    this.buckets.forEach((b) => {
      totals[b.key].task_ids = [...new Set(totals[b.key].task_ids)].sort((a, b) => a - b);
      totals[b.key].count = totals[b.key].task_ids.length;
    });

    return {
      totals,
      grandTotal,
      grandIds: [...grandIds].sort((a, b) => a - b),
    };
  }

  totalModalTitle(bucket: BucketDef): string {
    return `Итого · ${bucket.label}`;
  }
}
