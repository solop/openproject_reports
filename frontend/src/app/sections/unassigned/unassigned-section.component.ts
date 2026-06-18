import { Component, computed, inject } from '@angular/core';
import { ActivatedRoute } from '@angular/router';
import { METRICS_MIN_CREATED_DISPLAY } from '../../core/constants/report.constants';
import { UnassignedReport } from '../../core/models/report.models';
import { ReportDataService } from '../../core/services/report-data.service';
import { exportUnassignedHtml } from '../../core/utils/section-html-export.utils';
import { SimpleCountTableComponent } from '../../shared/simple-count-table/simple-count-table.component';
import { TaskCountLinkComponent } from '../../shared/task-count-link/task-count-link.component';
import { SectionWrapperComponent } from '../section-wrapper/section-wrapper.component';

type UnassignedField = 'no_developer' | 'no_technologist' | 'no_tester';

const UNASSIGNED_HELP_IDS: Record<UnassignedField, string> = {
  no_developer: 'no-dev',
  no_technologist: 'no-tech',
  no_tester: 'no-test',
};

@Component({
  selector: 'app-unassigned-section',
  standalone: true,
  imports: [SectionWrapperComponent, SimpleCountTableComponent, TaskCountLinkComponent],
  templateUrl: './unassigned-section.component.html',
})
export class UnassignedSectionComponent {
  private readonly route = inject(ActivatedRoute);
  private readonly data = inject(ReportDataService);

  readonly field = this.route.snapshot.data['field'] as UnassignedField;
  readonly helpSectionId = UNASSIGNED_HELP_IDS[this.field];
  readonly title = this.route.snapshot.data['title'] as string;
  readonly desc = this.route.snapshot.data['desc'] as string;
  readonly metricsMinCreated = METRICS_MIN_CREATED_DISPLAY;

  readonly report = computed((): UnassignedReport => {
    const meta = this.data.gapsMeta();
    return meta[this.field] ?? { total: 0, rows: [] };
  });

  readonly allTaskIds = computed(() => this.report().rows.flatMap((r) => r.task_ids));

  exportHtml(): void {
    exportUnassignedHtml(this.title, this.report());
  }
}
