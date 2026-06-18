import { Component, computed, inject } from '@angular/core';

import { CompletedWorkProjectRow } from '../../core/models/report.models';

import { ModalService } from '../../core/services/modal.service';

import { ReportDataService } from '../../core/services/report-data.service';
import { exportCompletedWorkProjectsHtml } from '../../core/utils/section-html-export.utils';

import { ProgressBarComponent } from '../../shared/progress-bar/progress-bar.component';

import { TaskCountLinkComponent } from '../../shared/task-count-link/task-count-link.component';

import { SectionWrapperComponent } from '../section-wrapper/section-wrapper.component';

@Component({
  selector: 'app-completed-work-projects',
  standalone: true,
  imports: [SectionWrapperComponent, TaskCountLinkComponent, ProgressBarComponent],
  templateUrl: './completed-work-projects.component.html',
})
export class CompletedWorkProjectsComponent {
  private readonly data = inject(ReportDataService);

  private readonly modal = inject(ModalService);

  readonly title = 'Отчет по проектам';

  readonly desc =
    'Невыполненные элементы структуры по проекту: основание → этап → направление → функц. задача. Фильтр периода в шапке не применяется.';

  readonly rows = computed((): CompletedWorkProjectRow[] => this.data.completedWorkProjectsData()?.rows ?? []);

  readonly totalNodes = computed(() => this.data.completedWorkProjectsData()?.total ?? 0);

  readonly canExport = computed(() => this.data.completedWorkProjectsData() != null);

  openTaskDetail(taskId: number): void {
    this.modal.openTaskDetail(taskId);
  }

  exportHtml(): void {
    exportCompletedWorkProjectsHtml(this.data.completedWorkProjectsData());
  }

  countModalTitle(project: string, line: { number: string; subject: string }): string {
    return `${project} · ${line.number}.${line.subject}`;
  }
}
