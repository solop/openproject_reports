import { Component, Input } from '@angular/core';

import {
  ManagerReportSummary,
  ManagerReportSummaryPrevious,
} from '../../core/models/report.models';
import { TaskCountLinkComponent } from '../task-count-link/task-count-link.component';

type SummaryCountKey =
  | 'no_developer'
  | 'no_technologist'
  | 'no_tester'
  | 'debt_blocked'
  | 'violations_hierarchy'
  | 'regressions';

type SummaryIdKey = `${SummaryCountKey}_ids`;
type SummaryPeriodIdKey = `${Exclude<SummaryCountKey, 'regressions'>}_period_ids`;

interface MetricDef {
  key: SummaryCountKey;
  idKey: SummaryIdKey;
  periodIdKey?: SummaryPeriodIdKey;
  label: string;
  modalTitle: string;
}

interface MetricItem {
  label: string;
  count: number;
  taskIds: number[];
  modalTitle: string;
  periodCount: number | null;
  periodTaskIds: number[];
  periodModalTitle: string | null;
  delta: number | null;
  addedIds: number[];
  removedIds: number[];
  netClickable: boolean;
  deltaModalTitle: string;
}

const METRIC_DEFS: MetricDef[] = [
  {
    key: 'no_developer',
    idKey: 'no_developer_ids',
    periodIdKey: 'no_developer_period_ids',
    label: 'Без разработчика',
    modalTitle: 'Без разработчика',
  },
  {
    key: 'no_technologist',
    idKey: 'no_technologist_ids',
    periodIdKey: 'no_technologist_period_ids',
    label: 'Без технолога',
    modalTitle: 'Без технолога',
  },
  {
    key: 'no_tester',
    idKey: 'no_tester_ids',
    periodIdKey: 'no_tester_period_ids',
    label: 'Без тестировщика',
    modalTitle: 'Без тестировщика',
  },
  {
    key: 'debt_blocked',
    idKey: 'debt_blocked_ids',
    periodIdKey: 'debt_blocked_period_ids',
    label: 'Тех. долг / стоп',
    modalTitle: 'Тех. долг / стоп',
  },
  {
    key: 'violations_hierarchy',
    idKey: 'violations_hierarchy_ids',
    periodIdKey: 'violations_hierarchy_period_ids',
    label: 'Нарушение иерархии',
    modalTitle: 'Нарушение иерархии: нет родителя',
  },
  {
    key: 'regressions',
    idKey: 'regressions_ids',
    label: 'Регрессия',
    modalTitle: 'Регрессия · технологи и разработчики',
  },
];

@Component({
  selector: 'app-manager-metric-cards',
  standalone: true,
  imports: [TaskCountLinkComponent],
  templateUrl: './manager-metric-cards.component.html',
})
export class ManagerMetricCardsComponent {
  @Input({ required: true }) summary!: ManagerReportSummary;
  @Input() previousSummary: ManagerReportSummaryPrevious | null = null;
  @Input() previousDate: string | null = null;
  @Input() showDelta = false;
  @Input() showPeriodCreated = false;
  @Input() periodScopeSuffix = 'неделя';
  @Input() deltaScopeLabel = '7 дней';

  get items(): MetricItem[] {
    const s = this.summary;

    return METRIC_DEFS.map((def) => {
      const taskIds = s[def.idKey];
      const count = taskIds.length;
      const previousIds = this.previousSummary?.[def.idKey] ?? [];
      const { addedIds, removedIds } = this.diffIds(taskIds, previousIds);
      const delta = this.deltaFor(addedIds, removedIds);
      const netClickable =
        delta !== null &&
        delta !== 0 &&
        (delta > 0 ? addedIds.length > 0 : removedIds.length > 0);

      const periodTaskIds =
        this.showPeriodCreated && def.periodIdKey ? s[def.periodIdKey] ?? [] : [];
      const periodCount =
        this.showPeriodCreated && def.periodIdKey ? periodTaskIds.length : null;

      return {
        label: def.label,
        count,
        taskIds,
        modalTitle: def.modalTitle,
        periodCount,
        periodTaskIds,
        periodModalTitle:
          periodCount !== null ? `${def.modalTitle} · создано за ${this.periodScopeSuffix}` : null,
        delta,
        addedIds,
        removedIds,
        netClickable,
        deltaModalTitle: this.formatDeltaModalTitle(addedIds, removedIds, delta),
      };
    });
  }

  deltaHint(): string | null {
    if (!this.showDelta || !this.previousDate) {
      return null;
    }
    return `Сравнение с состоянием на ${this.previousDate}: итоговое изменение числа задач в метрике за ${this.deltaScopeLabel} (вошло минус вышло).`;
  }

  formatDeltaModalTitle(
    addedIds: number[],
    removedIds: number[],
    delta: number | null,
  ): string {
    const previousDate = this.previousDate ?? '—';
    const addedCount = addedIds.length;
    const removedCount = removedIds.length;
    const totalTasks = addedCount + removedCount;
    const net =
      delta === null || delta === 0
        ? '0'
        : delta > 0
          ? `+${delta}`
          : `−${Math.abs(delta)}`;

    const changeParts: string[] = [];
    if (addedCount > 0) changeParts.push(`+${addedCount} вошло`);
    if (removedCount > 0) changeParts.push(`−${removedCount} вышло`);

    const changesText = changeParts.length
      ? `${changeParts.join(', ')} (итого ${net})`
      : `(итого ${net})`;

    return `Сравнение с состоянием на ${previousDate}: итоговое изменение числа задач в метрике за ${this.deltaScopeLabel} (вошло минус вышло). Список всех изменений: ${changesText}. (В выборке ${this.taskCountLabel(totalTasks)})`;
  }

  private taskCountLabel(count: number): string {
    const mod10 = count % 10;
    const mod100 = count % 100;
    if (mod10 === 1 && mod100 !== 11) return `${count} задача`;
    if (mod10 >= 2 && mod10 <= 4 && (mod100 < 10 || mod100 >= 20)) return `${count} задачи`;
    return `${count} задач`;
  }

  deltaClass(delta: number | null): string {
    if (delta === null) {
      return 'mgmt-metric-delta muted';
    }
    if (delta === 0) {
      return 'mgmt-metric-delta neutral';
    }
    return delta > 0 ? 'mgmt-metric-delta worse' : 'mgmt-metric-delta better';
  }

  deltaText(delta: number | null): string {
    if (delta === null) {
      return '';
    }
    if (delta === 0) {
      return '0';
    }
    const arrow = delta > 0 ? '↑' : '↓';
    const signed = delta > 0 ? `+${delta}` : `−${Math.abs(delta)}`;
    return `${arrow} ${signed}`;
  }

  deltaLinkClass(delta: number | null): string {
    return `clickable ${this.deltaClass(delta)}`;
  }

  private deltaFor(addedIds: number[], removedIds: number[]): number | null {
    if (!this.showDelta || !this.previousSummary) {
      return null;
    }
    return addedIds.length - removedIds.length;
  }

  private diffIds(
    currentIds: number[],
    previousIds: number[],
  ): { addedIds: number[]; removedIds: number[] } {
    const current = new Set(currentIds);
    const previous = new Set(previousIds);
    const addedIds = [...current].filter((id) => !previous.has(id)).sort((a, b) => a - b);
    const removedIds = [...previous].filter((id) => !current.has(id)).sort((a, b) => a - b);
    return { addedIds, removedIds };
  }
}
