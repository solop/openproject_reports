import { Component, computed, inject, signal } from '@angular/core';
import { EXECUTOR_BUCKET_LEGEND, SUMMARY_TYPE_TABS } from '../../core/constants/report.constants';
import { ExecutorRow } from '../../core/models/report.models';
import { ReportDataService } from '../../core/services/report-data.service';
import { ReportFilterService } from '../../core/services/report-filter.service';
import { summaryTypeTabId } from '../../core/utils/report.utils';
import { exportExecutorsProjectsHtml } from '../../core/utils/executors-export.utils';
import { ExecutorTreeTableComponent } from '../../shared/executor-tree-table/executor-tree-table.component';
import { TabBarComponent } from '../../shared/tab-bar/tab-bar.component';
import { SectionWrapperComponent } from '../section-wrapper/section-wrapper.component';

@Component({
  selector: 'app-summary-executors',
  standalone: true,
  imports: [SectionWrapperComponent, TabBarComponent, ExecutorTreeTableComponent],
  templateUrl: './summary-executors.component.html',
})
export class SummaryExecutorsComponent {
  private readonly data = inject(ReportDataService);
  private readonly filter = inject(ReportFilterService);

  readonly title = 'Исполнители × проекты';
  readonly baseDesc =
    'Группировка по исполнителю; «+» — проекты. Роли через запятую. Счётчики — по роли в задаче.';
  readonly bucketLegend = EXECUTOR_BUCKET_LEGEND;

  readonly typeTabs = SUMMARY_TYPE_TABS.map((t) => ({ id: t.id, label: t.label }));
  readonly activeTab = signal('all');

  readonly desc = computed(() => {
    const fd = this.filter.filterDesc();
    return fd ? `${this.baseDesc} ${fd}` : this.baseDesc;
  });

  readonly bucketLegendNote = computed(() => {
    const tab = this.activeTab();
    if (tab === 'functional') {
      return 'Вкладка «Функц. задачи» — те же правила классификации, что для задач и ошибок.';
    }
    if (tab === 'task' || tab === 'error') {
      return `Вкладка «${SUMMARY_TYPE_TABS.find((t) => t.id === tab)?.label}».`;
    }
    return 'Одинаковые правила для задач, ошибок и функц. задач.';
  });

  readonly rows = computed((): ExecutorRow[] => {
    const meta = this.data.summaryMeta();
    const tab = SUMMARY_TYPE_TABS.find((t) => t.id === this.activeTab());
    const typeKey = summaryTypeTabId(tab?.type ?? null);
    return meta.executors_by_type?.[typeKey] ?? meta.executors_by_project ?? [];
  });

  readonly canExport = computed(() => Array.isArray(this.data.summaryMeta().executors_by_project));

  readonly idPrefix = computed(() => `ep-${this.activeTab()}-`);

  onTabChange(id: string): void {
    this.activeTab.set(id);
  }

  exportHtml(): void {
    exportExecutorsProjectsHtml(this.data.summaryMeta(), this.filter.filterDesc());
  }
}
