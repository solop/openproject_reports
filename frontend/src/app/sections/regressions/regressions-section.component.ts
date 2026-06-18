import { Component, computed, inject } from '@angular/core';

import { ActivatedRoute } from '@angular/router';

import { ReportDataService } from '../../core/services/report-data.service';

import { ReportFilterService } from '../../core/services/report-filter.service';
import { exportRegressionsHtml } from '../../core/utils/section-html-export.utils';

import { SimpleCountTableComponent } from '../../shared/simple-count-table/simple-count-table.component';

import { TaskCountLinkComponent } from '../../shared/task-count-link/task-count-link.component';

import { SectionWrapperComponent } from '../section-wrapper/section-wrapper.component';



type RegressionsRole = 'tech' | 'dev';



@Component({

  selector: 'app-regressions-section',

  standalone: true,

  imports: [SectionWrapperComponent, SimpleCountTableComponent, TaskCountLinkComponent],

  templateUrl: './regressions-section.component.html',

})

export class RegressionsSectionComponent {

  private readonly route = inject(ActivatedRoute);

  private readonly data = inject(ReportDataService);

  private readonly filter = inject(ReportFilterService);



  readonly role = this.route.snapshot.data['regressionsRole'] as RegressionsRole;
  readonly helpSectionId = this.role === 'tech' ? 'regressions-tech' : 'regressions-dev';

  readonly title = this.route.snapshot.data['title'] as string;

  readonly baseDesc = this.route.snapshot.data['desc'] as string;

  readonly executorCol = this.route.snapshot.data['executorCol'] as string;



  readonly desc = computed(() => {

    const fd = this.filter.filterDesc();

    return fd ? `${this.baseDesc} ${fd}` : this.baseDesc;

  });



  readonly report = computed(() => this.data.regressionsData()[this.role] ?? null);

  readonly canExport = computed(() => this.report() != null);

  exportHtml(): void {
    exportRegressionsHtml(this.title, this.report(), this.executorCol, this.filter.filterDesc());
  }
}


