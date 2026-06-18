import { Component, Input } from '@angular/core';
import { CrossTabRow } from '../../core/models/report.models';
import { TaskCountLinkComponent } from '../task-count-link/task-count-link.component';

@Component({
  selector: 'app-cross-tab-table',
  standalone: true,
  imports: [TaskCountLinkComponent],
  templateUrl: './cross-tab-table.component.html',
})
export class CrossTabTableComponent {
  @Input({ required: true }) rows!: CrossTabRow[];
  @Input() keyField = 'Статус';
  @Input() idPrefix = '';

  readonly expanded = new Set<string>();

  subId(idx: number): string {
    return this.idPrefix + idx;
  }

  rowKey(row: CrossTabRow): string {
    return row.name ?? row.status ?? '';
  }

  allTaskIds(row: CrossTabRow): number[] {
    return row.projects.flatMap((p) => p.task_ids);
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
}
