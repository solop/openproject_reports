import { Component, Input, inject } from '@angular/core';
import { ModalService } from '../../core/services/modal.service';

export interface MetricDeltaModal {
  addedIds: number[];
  removedIds: number[];
  delta: number;
  title: string;
}

@Component({
  selector: 'app-task-count-link',
  standalone: true,
  template: `
    <span
      [class]="linkClass"
      [title]="title"
      (click)="open()"
    >{{ display }}</span>
  `,
})
export class TaskCountLinkComponent {
  private readonly modal = inject(ModalService);

  @Input() taskIds: number[] = [];
  @Input() label: number | string | null = null;
  @Input() title = 'Список задач';
  @Input() linkClass = 'clickable';
  @Input() metricDelta: MetricDeltaModal | null = null;

  @Input() set modalTitle(value: string) {
    if (value) this.title = value;
  }

  get display(): number | string {
    return this.label ?? this.taskIds.length;
  }

  open(): void {
    if (this.metricDelta) {
      this.modal.openMetricDelta(
        this.metricDelta.title,
        this.metricDelta.addedIds,
        this.metricDelta.removedIds,
      );
      return;
    }
    this.modal.openTasks(this.title, this.taskIds);
  }
}
