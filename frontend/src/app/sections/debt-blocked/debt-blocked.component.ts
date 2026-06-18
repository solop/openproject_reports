import { Component, computed, inject, signal } from '@angular/core';
import { DebtBlockedSlice } from '../../core/models/report.models';
import { ReportDataService } from '../../core/services/report-data.service';
import { exportDebtBlockedHtml } from '../../core/utils/section-html-export.utils';
import { CrossTabTableComponent } from '../../shared/cross-tab-table/cross-tab-table.component';
import { SimpleCountTableComponent } from '../../shared/simple-count-table/simple-count-table.component';
import { TabBarComponent } from '../../shared/tab-bar/tab-bar.component';
import { TaskCountLinkComponent } from '../../shared/task-count-link/task-count-link.component';
import { SectionWrapperComponent } from '../section-wrapper/section-wrapper.component';

const EMPTY_SLICE: DebtBlockedSlice = {
  total: 0,
  by_status: [],
  by_project: [],
  by_status_projects: [],
  task_ids: [],
};

@Component({
  selector: 'app-debt-blocked',
  standalone: true,
  imports: [
    SectionWrapperComponent,
    TabBarComponent,
    SimpleCountTableComponent,
    CrossTabTableComponent,
    TaskCountLinkComponent,
  ],
  templateUrl: './debt-blocked.component.html',
})
export class DebtBlockedComponent {
  private readonly data = inject(ReportDataService);

  readonly title = 'Тех. долг / стоп';
  readonly desc =
    'Тех. долг, приостановленные и заблокированные; фильтр периода не применяется. Вкладки: Всего, 30 / 14 / 7 дней.';

  readonly tabs = [
    { id: 'all', label: 'Всего', key: 'all' },
    { id: 'days_30', label: 'Последние 30 дней', key: 'days_30' },
    { id: 'days_14', label: 'Последние 14 дней', key: 'days_14' },
    { id: 'days_7', label: 'Последние 7 дней', key: 'days_7' },
  ];

  readonly activeTab = signal('all');

  readonly totalTasksAll = computed(() => this.data.manifest()?.meta.total_tasks_all ?? 0);

  readonly slice = computed((): DebtBlockedSlice => {
    const debt = this.data.risksData().full_export?.debt_blocked ?? {};
    const tab = this.tabs.find((t) => t.id === this.activeTab());
    return debt[tab?.key ?? 'all'] ?? EMPTY_SLICE;
  });

  readonly crossTabPrefix = computed(() => {
    const idx = this.tabs.findIndex((t) => t.id === this.activeTab());
    return `db${idx}-`;
  });

  readonly canExport = computed(() => this.data.risksData().full_export?.debt_blocked != null);

  onTabChange(id: string): void {
    this.activeTab.set(id);
  }

  exportHtml(): void {
    exportDebtBlockedHtml(
      this.data.risksData().full_export?.debt_blocked,
      this.totalTasksAll(),
    );
  }
}
