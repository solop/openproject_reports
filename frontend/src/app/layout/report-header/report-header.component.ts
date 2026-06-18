import { Component, Input, inject } from '@angular/core';
import { ReportDataService } from '../../core/services/report-data.service';
import { ReportFilterService } from '../../core/services/report-filter.service';
import { ModalService } from '../../core/services/modal.service';
import { TaskCountLinkComponent } from '../../shared/task-count-link/task-count-link.component';
import { FilterMode } from '../../core/models/report.models';

interface StatCard {
  label: string;
  value: number;
  kind: 'tasks' | 'projects' | 'statuses' | 'developers' | 'technologists' | 'testers';
  taskIds?: number[];
  modalTitle: string;
}

@Component({
  selector: 'app-report-header',
  standalone: true,
  imports: [TaskCountLinkComponent],
  templateUrl: './report-header.component.html',
})
export class ReportHeaderComponent {
  readonly data = inject(ReportDataService);
  readonly filter = inject(ReportFilterService);
  private readonly modal = inject(ModalService);

  @Input() hideStats = false;

  readonly presets = [
    { id: '7', label: '7д', title: 'Последние 7 дней' },
    { id: '14', label: '14д', title: 'Последние 14 дней' },
    { id: '30', label: '30д', title: 'Последние 30 дней' },
    { id: 'month-current', label: 'т.мес', title: 'Текущий месяц (с 1-го по сегодня)' },
    { id: 'month-prev', label: 'п.мес', title: 'Предыдущий календарный месяц' },
  ] as const;

  metaText(): string {
    const meta = this.data.manifest()?.meta;
    if (!meta) return '';
    return `Источник: ${meta.source} | Сформирован: ${meta.generated_at} | В выгрузке: ${meta.total_tasks_all} задач`;
  }

  statCards(): StatCard[] {
    const m = this.data.reportMeta();
    return [
      {
        label: 'В фильтре',
        value: m.total_tasks ?? 0,
        kind: 'tasks',
        taskIds: m.in_filter_ids ?? [],
        modalTitle: 'Задачи в фильтре',
      },
      {
        label: 'Проектов',
        value: m.projects_count ?? 0,
        kind: 'projects',
        modalTitle: 'Проекты',
      },
      {
        label: 'Статусов',
        value: m.statuses_count ?? 0,
        kind: 'statuses',
        modalTitle: 'Статусы',
      },
      {
        label: 'Разработчиков',
        value: m.devs_count ?? 0,
        kind: 'developers',
        modalTitle: 'Разработчики',
      },
      {
        label: 'Технологов',
        value: m.techs_count ?? 0,
        kind: 'technologists',
        modalTitle: 'Технологи',
      },
      {
        label: 'Тестировщиков',
        value: m.testers_count ?? 0,
        kind: 'testers',
        modalTitle: 'Тестировщики',
      },
    ];
  }

  setMode(mode: FilterMode): void {
    this.filter.setMode(mode);
  }

  setPreset(preset: string): void {
    this.filter.setPreset(preset);
  }

  onFromChange(event: Event): void {
    this.filter.setFromDate((event.target as HTMLInputElement).value);
  }

  onToChange(event: Event): void {
    this.filter.setToDate((event.target as HTMLInputElement).value);
  }

  openDirectory(kind: string, title: string, count: number): void {
    this.modal.openDirectory(kind, title, count);
  }

  exportFullHtml(): void {
    void this.filter.exportFullHtml();
  }
}
