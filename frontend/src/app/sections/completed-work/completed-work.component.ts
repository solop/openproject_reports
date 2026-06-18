import { Component, computed, inject, signal } from '@angular/core';
import { COMPLETED_WORK_ROLE_TABS } from '../../core/constants/report.constants';
import { CompletedWorkExecutorRow } from '../../core/models/report.models';
import { ModalService } from '../../core/services/modal.service';
import { ReportDataService } from '../../core/services/report-data.service';
import { ReportFilterService } from '../../core/services/report-filter.service';
import {
  exportCompletedWorkExcel,
  exportCompletedWorkTxt,
} from '../../core/utils/completed-work-export.utils';
import { exportCompletedWorkHtml } from '../../core/utils/section-html-export.utils';
import { TabBarComponent } from '../../shared/tab-bar/tab-bar.component';
import { TaskCountLinkComponent } from '../../shared/task-count-link/task-count-link.component';
import { SectionWrapperComponent } from '../section-wrapper/section-wrapper.component';

@Component({
  selector: 'app-completed-work',
  standalone: true,
  imports: [SectionWrapperComponent, TabBarComponent, TaskCountLinkComponent],
  templateUrl: './completed-work.component.html',
})
export class CompletedWorkComponent {
  private readonly data = inject(ReportDataService);
  private readonly filter = inject(ReportFilterService);
  private readonly modal = inject(ModalService);

  readonly title = 'Отчет по исполнителям';
  readonly baseDesc =
    'Вкладки по ролям: технологи, разработчики, тестировщики. Выполненная работа — тема задачи (subject).';

  readonly roleTabs = COMPLETED_WORK_ROLE_TABS.map((t) => ({ id: t.id, label: t.label }));
  readonly activeTab = signal('tech');

  readonly desc = computed(() => {
    const fd = this.filter.filterDesc();
    return fd ? `${this.baseDesc} ${fd}` : this.baseDesc;
  });

  readonly activeRole = computed(() => COMPLETED_WORK_ROLE_TABS.find((t) => t.id === this.activeTab())!);

  readonly fullReport = computed(() => this.data.completedWorkByExecutorData());

  readonly roleData = computed(() => {
    const report = this.fullReport();
    if (!report) {
      return { total: 0, rows: [] as CompletedWorkExecutorRow[] };
    }
    const role = this.activeRole().role;
    return report.by_role?.[role] ?? { total: 0, rows: [] };
  });

  readonly rows = computed((): CompletedWorkExecutorRow[] => this.roleData().rows ?? []);

  readonly canExport = computed(() => this.fullReport() !== null);

  onTabChange(id: string): void {
    this.activeTab.set(id);
  }

  openTaskDetail(taskId: number): void {
    this.modal.openTaskDetail(taskId);
  }

  exportTxt(): void {
    const report = this.fullReport();
    if (!report) return;
    exportCompletedWorkTxt(report, this.filter.filterDesc());
  }

  exportExcel(): void {
    const report = this.fullReport();
    if (!report) return;
    exportCompletedWorkExcel(report, this.filter.filterDesc());
  }

  exportHtml(): void {
    const report = this.fullReport();
    if (!report) return;
    exportCompletedWorkHtml(report, this.filter.filterDesc());
  }
}
