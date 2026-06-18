import { Component, computed, inject } from '@angular/core';

import { RouterLink } from '@angular/router';

import { ReportDataService } from '../../core/services/report-data.service';

import { ReportFilterService } from '../../core/services/report-filter.service';

import { HelpContentComponent } from '../../shared/help-content/help-content.component';

import { SectionWrapperComponent } from '../section-wrapper/section-wrapper.component';



const NO_LINK_SECTIONS = new Set(['general', 'modal', 'filter', 'help']);



@Component({

  selector: 'app-help',

  standalone: true,

  imports: [SectionWrapperComponent, RouterLink, HelpContentComponent],

  templateUrl: './help.component.html',

})

export class HelpComponent {

  private readonly data = inject(ReportDataService);

  private readonly filter = inject(ReportFilterService);



  readonly baseDesc = 'Детальная методика формирования каждого раздела отчёта.';



  readonly desc = computed(() => {

    const fd = this.filter.filterDesc();

    return fd ? `${this.baseDesc} ${fd}` : this.baseDesc;

  });



  readonly helpSections = computed(() => this.data.manifest()?.help ?? []);



  readonly meta = computed(() => this.data.manifest()?.meta);



  showLink(sectionId: string): boolean {

    return !!sectionId && !NO_LINK_SECTIONS.has(sectionId);

  }

}

