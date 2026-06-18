import { Component, computed, inject } from '@angular/core';
import { ActivatedRoute } from '@angular/router';
import { METRICS_MIN_CREATED_DISPLAY, STALE_SCOPE_DAYS } from '../../core/constants/report.constants';
import { StaleReport } from '../../core/models/report.models';
import { ReportDataService } from '../../core/services/report-data.service';
import { exportStaleHtml } from '../../core/utils/section-html-export.utils';
import { CrossTabTableComponent } from '../../shared/cross-tab-table/cross-tab-table.component';
import { TaskCountLinkComponent } from '../../shared/task-count-link/task-count-link.component';
import { SectionWrapperComponent } from '../section-wrapper/section-wrapper.component';

type StaleKey = 'days_14' | 'days_30';

const STALE_HELP_IDS: Record<StaleKey, string> = {
  days_14: 'stale-2w',
  days_30: 'stale-1m',
};

const EMPTY_STALE: StaleReport = {
  total: 0,
  task_ids: [],
  reference_date: '—',
  scope_from_date: '—',
  cutoff_date: '—',
  by_status_projects: [],
};

@Component({
  selector: 'app-stale-status',
  standalone: true,
  imports: [SectionWrapperComponent, CrossTabTableComponent, TaskCountLinkComponent],
  templateUrl: './stale-status.component.html',
})
export class StaleStatusComponent {
  private readonly route = inject(ActivatedRoute);
  private readonly data = inject(ReportDataService);

  readonly staleKey = this.route.snapshot.data['staleKey'] as StaleKey;
  readonly helpSectionId = STALE_HELP_IDS[this.staleKey];
  readonly title = this.route.snapshot.data['title'] as string;
  readonly desc = this.route.snapshot.data['desc'] as string;
  readonly metricsMinCreated = METRICS_MIN_CREATED_DISPLAY;
  readonly staleScopeDays = STALE_SCOPE_DAYS;

  readonly stale = computed((): StaleReport => {
    const stale = this.data.risksData().full_export?.stale;
    return stale?.[this.staleKey] ?? EMPTY_STALE;
  });

  readonly canExport = computed(() => this.data.risksData().full_export?.stale != null);

  exportHtml(): void {
    exportStaleHtml(this.title, this.stale(), this.staleScopeDays);
  }
}
