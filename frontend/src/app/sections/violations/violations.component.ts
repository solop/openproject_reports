import { Component, computed, inject } from '@angular/core';
import { ReportDataService } from '../../core/services/report-data.service';
import { ReportFilterService } from '../../core/services/report-filter.service';
import { exportViolationsHtml } from '../../core/utils/section-html-export.utils';
import { SimpleCountTableComponent } from '../../shared/simple-count-table/simple-count-table.component';
import { TaskCountLinkComponent } from '../../shared/task-count-link/task-count-link.component';
import { SectionWrapperComponent } from '../section-wrapper/section-wrapper.component';

@Component({
  selector: 'app-violations',
  standalone: true,
  imports: [SectionWrapperComponent, SimpleCountTableComponent, TaskCountLinkComponent],
  templateUrl: './violations.component.html',
})
export class ViolationsComponent {
  private readonly data = inject(ReportDataService);
  private readonly filter = inject(ReportFilterService);

  readonly title = 'Нарушение иерархии';
  readonly desc =
    'Задачи без родителя, если тип не Основание, Направление, Запрос DevOps или Ошибка. Учитывается фильтр периода в шапке.';

  readonly violations = computed(() => this.data.gapsViolations());
  readonly filterDesc = this.filter.filterDesc;

  readonly allowedTypes = computed(
    () => this.data.manifest()?.meta.parent_optional_types ?? ['Основание', 'Направление', 'Запрос DevOps', 'Ошибка'],
  );

  readonly allowedTypesText = computed(() =>
    this.allowedTypes()
      .map((t) => `«${t}»`)
      .join(', '),
  );

  readonly canExport = computed(() => this.violations() != null);

  exportHtml(): void {
    exportViolationsHtml(this.violations(), this.filter.filterDesc(), this.allowedTypesText());
  }
}
