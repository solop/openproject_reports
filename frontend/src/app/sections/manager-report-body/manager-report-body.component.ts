import { Component, Input } from '@angular/core';
import { METRICS_MIN_CREATED_DISPLAY } from '../../core/constants/report.constants';
import { ManagerReport } from '../../core/models/report.models';
import { ManagerMetricCardsComponent } from '../../shared/manager-metric-cards/manager-metric-cards.component';
import { StatusStatsTableComponent } from '../../shared/status-stats-table/status-stats-table.component';

@Component({
  selector: 'app-manager-report-body',
  standalone: true,
  imports: [
    ManagerMetricCardsComponent,
    StatusStatsTableComponent,
  ],
  templateUrl: './manager-report-body.component.html',
})
export class ManagerReportBodyComponent {
  readonly metricsMinCreated = METRICS_MIN_CREATED_DISPLAY;

  @Input({ required: true }) report!: ManagerReport;
  @Input() showMetricDelta = false;
  @Input() showMetricCards = true;
  @Input() periodScope: 'week' | 'month' = 'week';

  get periodScopeSuffix(): string {
    return this.periodScope === 'month' ? 'месяц' : 'неделя';
  }

  get periodScopeLabel(): string {
    return this.periodScope === 'month' ? 'месяц' : 'неделю';
  }

  get deltaScopeLabel(): string {
    return this.periodScope === 'month' ? 'месяц' : '7 дней';
  }
}
