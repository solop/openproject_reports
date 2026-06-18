import { Component, computed, effect, inject, OnInit } from '@angular/core';

import { NavigationEnd, Router, RouterOutlet } from '@angular/router';

import { filter } from 'rxjs/operators';

import { sectionIdFromUrl } from '../../core/config/sections.registry';

import { ReportDataService } from '../../core/services/report-data.service';

import { ReportFilterService } from '../../core/services/report-filter.service';

import { ReportHeaderComponent } from '../report-header/report-header.component';

import { ReportSidebarComponent } from '../report-sidebar/report-sidebar.component';

import { ReportModalComponent } from '../../modal/report-modal/report-modal.component';
import { HelpModalComponent } from '../../modal/help-modal/help-modal.component';



@Component({

  selector: 'app-report-shell',

  standalone: true,

  imports: [ReportHeaderComponent, ReportSidebarComponent, RouterOutlet, ReportModalComponent, HelpModalComponent],

  templateUrl: './report-shell.component.html',

})

export class ReportShellComponent implements OnInit {

  private readonly router = inject(Router);

  private readonly data = inject(ReportDataService);

  private readonly filter = inject(ReportFilterService);

  private sectionLoadSeq = 0;

  readonly hideStats = computed(() => this.router.url.includes('settings-teams'));

  readonly sectionLoading = this.data.sectionLoading;

  readonly sectionLoadingMessage = this.data.sectionLoadingMessage;



  constructor() {

    effect(() => {

      document.body.classList.toggle('settings-section-active', this.hideStats());

    });

  }



  ngOnInit(): void {

    void this.loadCurrentSection(this.router.url);

    this.router.events

      .pipe(filter((event): event is NavigationEnd => event instanceof NavigationEnd))

      .subscribe((event) => void this.loadCurrentSection(event.urlAfterRedirects));

  }



  private async loadCurrentSection(url: string): Promise<void> {

    const seq = ++this.sectionLoadSeq;

    const sectionId = sectionIdFromUrl(url);

    try {

      await this.filter.loadForSection(sectionId);

      if (seq !== this.sectionLoadSeq) return;

      await this.data.loadForSection(sectionId);

    } catch {

      /* ошибка отображается в overlay / section-loading */

    }

  }

}


