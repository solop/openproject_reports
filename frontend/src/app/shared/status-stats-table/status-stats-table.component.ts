import { Component, Input } from '@angular/core';
import { MANAGER_STATUS_COLUMNS } from '../../core/constants/report.constants';

type ManagerStatusColumn = (typeof MANAGER_STATUS_COLUMNS)[number];
import { StatusStatsRow } from '../../core/models/report.models';
import { TaskCountLinkComponent } from '../task-count-link/task-count-link.component';

interface StatusStatsTotals {
  columnTotals: Record<string, number>;
  columnIds: Record<string, number[]>;
  grandTotal: number;
  grandIds: number[];
  stale2wTotal: number;
  stale2wTotalIds: number[];
  stale1mTotal: number;
  stale1mTotalIds: number[];
}

@Component({
  selector: 'app-status-stats-table',
  standalone: true,
  imports: [TaskCountLinkComponent],
  templateUrl: './status-stats-table.component.html',
})
export class StatusStatsTableComponent {
  readonly columns = MANAGER_STATUS_COLUMNS;

  @Input({ required: true }) rows!: StatusStatsRow[];
  @Input() rowHeader = 'Проект';
  @Input() showTotal = true;
  @Input() stale2wByProject?: Record<string, { count: number; task_ids: number[] }>;
  @Input() stale1mByProject?: Record<string, { count: number; task_ids: number[] }>;

  get totals(): StatusStatsTotals {
    const columnTotals: Record<string, number> = {};
    const columnIdSets: Record<string, Set<number>> = {};
    const grandIdSet = new Set<number>();
    let grandTotal = 0;
    let stale2wTotal = 0;
    let stale1mTotal = 0;
    const stale2wTotalIds = new Set<number>();
    const stale1mTotalIds = new Set<number>();

    this.columns.forEach((c) => {
      columnTotals[c.id] = 0;
      columnIdSets[c.id] = new Set();
    });

    this.rows.forEach((r) => {
      this.columns.forEach((c) => {
        columnTotals[c.id] += r.counts[c.id] || 0;
        (r.task_ids?.[c.id] || []).forEach((id) => {
          columnIdSets[c.id].add(id);
          grandIdSet.add(id);
        });
      });
      grandTotal += r.total;
      if (this.stale2wByProject) {
        const s2 = this.stale2wByProject[r.name] || { count: 0, task_ids: [] };
        stale2wTotal += s2.count;
        s2.task_ids.forEach((id) => stale2wTotalIds.add(id));
      }
      if (this.stale1mByProject) {
        const s1 = this.stale1mByProject[r.name] || { count: 0, task_ids: [] };
        stale1mTotal += s1.count;
        s1.task_ids.forEach((id) => stale1mTotalIds.add(id));
      }
    });

    const columnIds: Record<string, number[]> = {};
    this.columns.forEach((c) => {
      columnIds[c.id] = [...columnIdSets[c.id]].sort((a, b) => a - b);
    });

    return {
      columnTotals,
      columnIds,
      grandTotal,
      grandIds: [...grandIdSet].sort((a, b) => a - b),
      stale2wTotal,
      stale2wTotalIds: [...stale2wTotalIds].sort((a, b) => a - b),
      stale1mTotal,
      stale1mTotalIds: [...stale1mTotalIds].sort((a, b) => a - b),
    };
  }

  columnLabel(column: ManagerStatusColumn): string {
    return column.short;
  }

  columnHint(column: ManagerStatusColumn): string {
    const prefix =
      'source' in column && column.source === 'created' ? 'По дате создания: ' : 'По истории: ';
    return prefix + column.label;
  }

  rowCount(row: StatusStatsRow, columnId: string): number {
    return row.counts[columnId] || 0;
  }

  rowTaskIds(row: StatusStatsRow, columnId: string): number[] {
    return row.task_ids?.[columnId] || [];
  }

  rowModalTitle(row: StatusStatsRow, label: string): string {
    return `${row.name} · ${label}`;
  }

  rowUniqueIds(row: StatusStatsRow): number[] {
    const ids = this.columns.flatMap((c) => row.task_ids?.[c.id] || []);
    return [...new Set(ids)].sort((a, b) => a - b);
  }

  stale2w(row: StatusStatsRow): { count: number; task_ids: number[] } {
    return this.stale2wByProject?.[row.name] || { count: 0, task_ids: [] };
  }

  stale1m(row: StatusStatsRow): { count: number; task_ids: number[] } {
    return this.stale1mByProject?.[row.name] || { count: 0, task_ids: [] };
  }

  totalModalTitle(label: string): string {
    return `Итого · ${label}`;
  }
}
