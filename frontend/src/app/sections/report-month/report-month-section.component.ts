import { Component, computed, inject, signal } from '@angular/core';
import { ManagerReport } from '../../core/models/report.models';
import { ReportDataService } from '../../core/services/report-data.service';
import { exportManagerMonthHtml } from '../../core/utils/section-html-export.utils';
import { TabBarComponent } from '../../shared/tab-bar/tab-bar.component';
import { SectionWrapperComponent } from '../section-wrapper/section-wrapper.component';
import { ManagerReportBodyComponent } from '../manager-report-body/manager-report-body.component';

@Component({
  selector: 'app-report-month-section',
  standalone: true,
  imports: [SectionWrapperComponent, TabBarComponent, ManagerReportBodyComponent],
  templateUrl: './report-month-section.component.html',
})
export class ReportMonthSectionComponent {
  private readonly data = inject(ReportDataService);

  readonly title = 'Отчёт за месяц';
  readonly desc =
    'Те же карточки и таблица по проектам за текущий / предыдущий месяц. Фильтр периода в шапке не применяется.';

  readonly tabs = [
    { id: 'current', label: 'Текущий месяц' },
    { id: 'prev', label: 'Предыдущий месяц' },
  ];

  readonly activeTab = signal('current');

  readonly totalTasksAll = computed(() => this.data.manifest()?.meta.total_tasks_all ?? 0);

  readonly monthReport = computed((): ManagerReport | null => {
    const reports = this.data.managerData().manager_reports;
    return this.activeTab() === 'current'
      ? (reports?.month_current ?? null)
      : (reports?.month_prev ?? null);
  });

  reportForTab(tabId: string): ManagerReport | null {
    const reports = this.data.managerData().manager_reports;
    return tabId === 'current'
      ? (reports?.month_current ?? null)
      : (reports?.month_prev ?? null);
  }

  readonly canExport = computed(() => !!this.data.managerData().manager_reports?.month_current);

  print(): void {
    window.print();
  }

  exportHtml(): void {
    const reports = this.data.managerData().manager_reports;
    exportManagerMonthHtml(reports?.month_current, reports?.month_prev, this.totalTasksAll());
  }

  onTabChange(id: string): void {
    this.activeTab.set(id);
    if (id === 'prev') {
      void this.data.ensureManagerMonthPrev();
    }
  }
}
