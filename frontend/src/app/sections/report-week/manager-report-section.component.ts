import { Component, computed, inject } from '@angular/core';
import { ReportDataService } from '../../core/services/report-data.service';
import { exportManagerWeekHtml } from '../../core/utils/section-html-export.utils';
import { SectionWrapperComponent } from '../section-wrapper/section-wrapper.component';
import { ManagerReportBodyComponent } from '../manager-report-body/manager-report-body.component';

@Component({
  selector: 'app-manager-report-section',
  standalone: true,
  imports: [SectionWrapperComponent, ManagerReportBodyComponent],
  templateUrl: './manager-report-section.component.html',
})
export class ManagerReportSectionComponent {
  private readonly data = inject(ReportDataService);

  readonly title = 'Отчёт за неделю';
  readonly desc =
    'Пробелы ведения, тех. долг, нарушение иерархии и статистика по проектам. Фильтр периода в шапке не применяется.';

  readonly totalTasksAll = computed(() => this.data.manifest()?.meta.total_tasks_all ?? 0);
  readonly weekReport = computed(() => this.data.managerData().manager_reports?.week ?? null);
  readonly canExport = computed(() => this.weekReport() !== null);

  print(): void {
    window.print();
  }

  exportHtml(): void {
    exportManagerWeekHtml(this.weekReport(), this.totalTasksAll());
  }
}
