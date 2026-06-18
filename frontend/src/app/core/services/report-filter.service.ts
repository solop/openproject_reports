import { Injectable, computed, signal } from '@angular/core';

import { FilterMode, ReportMeta, StatusStatsBundle, ViolationsReport } from '../models/report.models';
import { ReportApiClient, CommonFilterParams } from '../api/report-api.client';
import { FILTER_MODE_LABELS } from '../constants/report.constants';
import {
  sectionApiSection,
  sectionDataNeeds,
  SECTION_RATING_ROLE,
  SECTION_REGRESSIONS_ROLE,
} from '../config/sections.registry';
import {
  formatRuDate,
  getPresetRange,
  parseInputDateEnd,
  parseInputDateStart,
  toInputDate,
  computeFilterSummary,
} from '../utils/report.utils';
import { ReportDataService } from './report-data.service';
import {
  buildFullReportExportContext,
  exportFullReportHtml,
} from '../utils/section-html-export.utils';

const GAPS_META_FIELD: Partial<
  Record<string, 'no_developer' | 'no_technologist' | 'no_tester'>
> = {
  'no-dev': 'no_developer',
  'no-tech': 'no_technologist',
  'no-test': 'no_tester',
};

const SECTIONS_WITHOUT_FILTER_TASKS = new Set([
  'report-week',
  'report-month',
  'completed-work',
  'completed-work-projects',
]);

@Injectable({ providedIn: 'root' })
export class ReportFilterService {
  readonly mode = signal<FilterMode>('status_changed');
  readonly fromDate = signal(toInputDate(getPresetRange('7').from));
  readonly toDate = signal(toInputDate(getPresetRange('7').to));
  readonly refreshing = signal(false);
  readonly fullExporting = signal(false);
  readonly hint = signal('');
  readonly activeSectionId = signal('report-week');

  readonly filterDesc = computed(() => {
    const from = this.fromDate();
    const to = this.toDate();
    if (!from || !to) return '';
    const mode = this.mode();
    const label = FILTER_MODE_LABELS[mode] || 'Период';
    const manifest = this.data.manifest();
    const meta = this.data.reportMeta();
    const n =
      meta.in_filter_ids != null
        ? (meta.total_tasks ?? 0)
        : this.data.allTasks().length
          ? (meta.total_tasks ?? 0)
          : null;

    const dates = `${formatRuDate(parseInputDateStart(from))} — ${formatRuDate(parseInputDateEnd(to))}`;
    if (n === null) {
      return `Фильтр «${label}»: ${dates}.`;
    }
    let extra = '';
    if (mode === 'status_changed' && manifest?.meta.tasks_without_status_history) {
      extra = ` · без истории статусов: ${manifest.meta.tasks_without_status_history}`;
    }
    return `Фильтр «${label}»: ${dates}. Показано ${n} из ${manifest?.meta.total_tasks_all ?? 0} задач${extra}.`;
  });

  constructor(
    private readonly data: ReportDataService,
    private readonly api: ReportApiClient,
  ) {}

  setActiveSection(sectionId: string): void {
    this.activeSectionId.set(sectionId);
  }

  setMode(mode: FilterMode): void {
    this.mode.set(mode);
    void this.loadForSection(this.activeSectionId());
  }

  setPreset(preset: string): void {
    const r = getPresetRange(preset);
    this.fromDate.set(toInputDate(r.from));
    this.toDate.set(toInputDate(r.to));
    void this.loadForSection(this.activeSectionId());
  }

  setFromDate(value: string): void {
    this.fromDate.set(value);
    void this.loadForSection(this.activeSectionId());
  }

  setToDate(value: string): void {
    this.toDate.set(value);
    void this.loadForSection(this.activeSectionId());
  }

  async exportFullHtml(): Promise<void> {
    const params = this.buildFilterParams();
    if (!params) {
      this.hint.set('Укажите период фильтра для полного экспорта.');
      return;
    }
    if (this.fullExporting()) {
      return;
    }

    this.fullExporting.set(true);
    this.hint.set('Подготовка полного HTML-экспорта…');
    try {
      await this.data.loadExportData(params);
      const ctx = buildFullReportExportContext(
        this.data,
        this.filterDesc(),
        this.data.completedWorkByExecutorData(),
      );
      exportFullReportHtml(ctx);
      this.hint.set(this.filterDesc());
    } catch {
      this.hint.set('Не удалось выполнить полный HTML-экспорт.');
    } finally {
      this.fullExporting.set(false);
    }
  }

  getFilteredTasks() {
    return this.data.allTasks();
  }

  private buildFilterParams(): CommonFilterParams | undefined {
    const from = this.fromDate();
    const to = this.toDate();
    if (!from || !to) return undefined;
    return { mode: this.mode(), from, to };
  }

  /** Загружает API с параметрами фильтра для текущего раздела. */
  async loadForSection(sectionId: string): Promise<void> {
    this.setActiveSection(sectionId);
    this.data.setFilterParams(this.buildFilterParams());
    const needs = sectionDataNeeds(sectionId);
    const filterNeeds = needs.filter(
      (n) => n === 'summary' || n === 'gaps' || n === 'ratings' || n === 'regressions',
    );
    const periodReportNeeds = needs.filter((n) => n === 'completed-work-executors');
    if (!filterNeeds.length && !periodReportNeeds.length) {
      await this.refreshFilterMeta();
      this.hint.set(this.filterDesc());
      return;
    }

    const from = this.fromDate();
    const to = this.toDate();
    if (!from || !to) return;

    this.refreshing.set(true);
    this.hint.set('Обновление данных…');
    const mode = this.mode();
    const params = this.buildFilterParams();

    try {
      const tasks: Promise<void>[] = [];
      if (filterNeeds.includes('summary')) {
        tasks.push(this.loadSummary(sectionId, mode, from, to));
      }
      if (filterNeeds.includes('gaps')) {
        tasks.push(this.loadGaps(sectionId, mode, from, to));
      }
      if (filterNeeds.includes('ratings')) {
        tasks.push(this.loadRatings(sectionId, mode, from, to));
      }
      if (filterNeeds.includes('regressions')) {
        tasks.push(this.loadRegressions(sectionId, mode, from, to));
      }
      if (periodReportNeeds.includes('completed-work-executors') && params) {
        tasks.push(this.data.loadCompletedWorkExecutors(params));
      }
      await Promise.all(tasks);
    } catch {
      /* ошибки отдельных запросов обрабатываются в load* */
    } finally {
      await this.refreshFilterMeta();
      this.hint.set(this.filterDesc());
      this.refreshing.set(false);
    }
  }

  private async refreshFilterMeta(): Promise<void> {
    const params = this.buildFilterParams();
    if (!params) return;

    if (SECTIONS_WITHOUT_FILTER_TASKS.has(this.activeSectionId())) {
      try {
        const summary = await this.api.getFilterSummary(params);
        this.data.mergeReportMeta(summary);
      } catch {
        /* шапка сохранит предыдущие значения */
      }
      return;
    }

    try {
      await this.data.ensureTasks();
      if (sectionDataNeeds(this.activeSectionId()).includes('status-history')) {
        await this.data.ensureStatusHistory();
      }
      this.data.mergeReportMeta(computeFilterSummary(this.getFilteredTasks()));
    } catch {
      /* шапка покажет нули до загрузки задач */
    }
  }

  private async loadSummary(sectionId: string, mode: FilterMode, from: string, to: string): Promise<void> {
    const section = sectionApiSection(sectionId);
    if (!section) return;
    try {
      const resp = await this.api.getSummary(section, mode, from, to);
      if (section === 'exec-projects') {
        this.data.mergeSummaryMeta({
          ...(resp['filter_summary'] as ReportMeta),
          executors_by_project: resp['executors_by_project'],
          executors_by_type: resp['executors_by_type'],
        } as ReportMeta);
        return;
      }
      if (['projects', 'teams', 'authors'].includes(section)) {
        const { section: _s, ...bundle } = resp;
        if (Object.keys(bundle).length) {
          this.data.mergeStatusStatsBundle(bundle as StatusStatsBundle);
        }
      }
    } catch {
      /* таблица останется пустой */
    }
  }

  private async loadGaps(sectionId: string, mode: FilterMode, from: string, to: string): Promise<void> {
    const section = sectionApiSection(sectionId);
    if (!section) return;
    try {
      const resp = await this.api.getGaps(section, mode, from, to);
      if (section === 'violations') {
        this.data.updateViolationsFiltered(resp['report'] as ViolationsReport);
        return;
      }
      const field = GAPS_META_FIELD[sectionId];
      if (field) {
        const patch: Partial<ReportMeta> = { [field]: resp['report'] };
        this.data.mergeGapsMeta(patch);
      }
    } catch {
      /* раздел покажет пустое состояние */
    }
  }

  private async loadRegressions(sectionId: string, mode: FilterMode, from: string, to: string): Promise<void> {
    const role = SECTION_REGRESSIONS_ROLE[sectionId];
    if (!role) return;
    try {
      const resp = await this.api.getRegressions(role, mode, from, to);
      this.data.setRegressionsReport(role, resp.report);
      if (resp.filter_summary) {
        this.data.mergeRegressionsMeta(resp.filter_summary);
      }
    } catch {
      /* раздел покажет пустое состояние */
    }
  }

  private async loadRatings(sectionId: string, mode: FilterMode, from: string, to: string): Promise<void> {
    const role = SECTION_RATING_ROLE[sectionId];
    if (!role) return;
    try {
      const resp = await this.api.getRatings(role, mode, from, to);
      this.data.mergeRatingsMeta({
        ...(resp.filter_summary ?? {}),
        [resp.field]: resp.rows,
      } as ReportMeta);
    } catch {
      /* рейтинг останется пустым */
    }
  }
}
