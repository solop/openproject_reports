import { Component, Input } from '@angular/core';
import { TaskCountLinkComponent } from '../task-count-link/task-count-link.component';

export interface SimpleCountRow {
  name?: string;
  status?: string;
  project?: string;
  count?: number;
  total?: number;
  task_ids: number[];
}

@Component({
  selector: 'app-simple-count-table',
  standalone: true,
  imports: [TaskCountLinkComponent],
  templateUrl: './simple-count-table.component.html',
})
export class SimpleCountTableComponent {
  @Input({ required: true }) rows!: SimpleCountRow[];
  @Input() nameCol = 'Название';

  rowName(row: SimpleCountRow): string {
    return row.name ?? row.status ?? row.project ?? '';
  }

  rowCount(row: SimpleCountRow): number {
    const ids = row.task_ids || [];
    return row.count ?? row.total ?? ids.length;
  }
}
