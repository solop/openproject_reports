import { Component, computed, inject, signal } from '@angular/core';
import { ActivatedRoute } from '@angular/router';
import { SUMMARY_TYPE_TABS } from '../../core/constants/report.constants';
import { StatusStatsRow } from '../../core/models/report.models';
import { ReportDataService } from '../../core/services/report-data.service';
import { ReportFilterService } from '../../core/services/report-filter.service';
import { statusStatsGroupFieldKey, summaryTypeTabId } from '../../core/utils/report.utils';
import { exportSummaryStatusHtml } from '../../core/utils/section-html-export.utils';
import { StatusStatsTableComponent } from '../../shared/status-stats-table/status-stats-table.component';
import { TabBarComponent } from '../../shared/tab-bar/tab-bar.component';
import { SectionWrapperComponent } from '../section-wrapper/section-wrapper.component';

@Component({
  selector: 'app-summary-status',
  standalone: true,
  imports: [SectionWrapperComponent, TabBarComponent, StatusStatsTableComponent],
  templateUrl: './summary-status.component.html',
})
export class SummaryStatusComponent {
  private readonly route = inject(ActivatedRoute);
  private readonly data = inject(ReportDataService);
  private readonly filter = inject(ReportFilterService);

  readonly groupField = this.route.snapshot.data['groupField'] as 'project' | 'project_team' | 'author';
  readonly helpSectionId = this.route.snapshot.data['helpSectionId'] as string;
  readonly rowHeader = this.route.snapshot.data['rowHeader'] as string;
  readonly title = this.route.snapshot.data['title'] as string;
  readonly baseDesc = this.route.snapshot.data['desc'] as string;

  readonly typeTabs = SUMMARY_TYPE_TABS.map((t) => ({ id: t.id, label: t.label }));
  readonly activeTab = signal('all');

  readonly desc = computed(() => {
    const fd = this.filter.filterDesc();
    return fd ? `${this.baseDesc} ${fd}` : this.baseDesc;
  });

  readonly rows = computed((): StatusStatsRow[] => {
    this.filter.mode();
    this.filter.fromDate();
    this.filter.toDate();
    const bundle = this.data.summaryStatusBundle();
    const bundleKey = statusStatsGroupFieldKey(this.groupField);
    const groupData = bundle[bundleKey as keyof typeof bundle] as Record<string, StatusStatsRow[]> | undefined;
    const tab = SUMMARY_TYPE_TABS.find((t) => t.id === this.activeTab());
    const typeKey = summaryTypeTabId(tab?.type ?? null);
    return groupData?.[typeKey] ?? [];
  });

  readonly canExport = computed(() => this.data.summaryStatusBundle() != null);

  onTabChange(id: string): void {
    this.activeTab.set(id);
  }

  exportHtml(): void {
    exportSummaryStatusHtml(
      this.title,
      this.rowHeader,
      this.data.summaryStatusBundle(),
      this.groupField,
      this.filter.filterDesc(),
    );
  }
}
