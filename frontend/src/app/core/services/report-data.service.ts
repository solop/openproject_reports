import { Injectable, signal } from '@angular/core';

import {
  AggregatesData,
  HierarchyData,
  ManagerReport,
  Manifest,
  ReportMeta,
  ReportTask,
  StatusHistoryEntry,
  TaskActivity,
  ViolationsReport,
  RegressionReport,
  StatusStatsBundle,
  CompletedWorkByProjectReport,
  CompletedWorkReport,
} from '../models/report.models';
import { ReportApiClient, CommonFilterParams } from '../api/report-api.client';
import {
  sectionDataNeeds,
  SECTION_MANAGER_PERIOD,
  SECTION_RISKS_SECTION,
} from '../config/sections.registry';

@Injectable({ providedIn: 'root' })
export class ReportDataService {
  readonly loading = signal(true);
  readonly loadError = signal<string | null>(null);
  readonly loadingMessage = signal('Загрузка навигации…');

  readonly sectionLoading = signal<string | null>(null);
  readonly sectionLoadingMessage = signal('');

  manifest = signal<Manifest | null>(null);
  allTasks = signal<ReportTask[]>([]);
  taskMap = signal<Record<number, ReportTask>>({});
  reportMeta = signal<ReportMeta>({} as ReportMeta);
  statusHistoryMap = signal<Record<string, StatusHistoryEntry[]> | null>(null);
  managerData = signal<AggregatesData>({});
  risksData = signal<AggregatesData>({});
  summaryMeta = signal<Partial<ReportMeta>>({});
  summaryStatusBundle = signal<StatusStatsBundle>({});
  gapsMeta = signal<Partial<ReportMeta>>({});
  gapsViolations = signal<ViolationsReport | null>(null);
  ratingsMeta = signal<Partial<ReportMeta>>({});
  regressionsData = signal<Record<string, RegressionReport>>({});
  completedWorkProjectsData = signal<CompletedWorkByProjectReport | null>(null);
  completedWorkByExecutorData = signal<CompletedWorkReport | null>(null);

  private statusHistory: Record<string, StatusHistoryEntry[]> | null = null;
  private workPackageRawCache: Record<number, unknown> = {};

  private activeFilter: CommonFilterParams | undefined;
  private filterCacheKey = '';

  private manifestLoaded = false;
  private tasksLoaded = false;

  private manifestPromise: Promise<void> | null = null;
  private tasksPromise: Promise<void> | null = null;
  private statusHistoryPromise: Promise<Record<string, StatusHistoryEntry[]>> | null = null;
  private sectionPromises = new Map<string, Promise<void>>();
  private sectionLoadToken = 0;
  private childTasksLoadedParents = new Set<number>();

  constructor(private readonly api: ReportApiClient) {}

  setFilterParams(filter: CommonFilterParams | undefined): void {
    const key = filter ? `${filter.mode}|${filter.from}|${filter.to}` : '';
    if (key === this.filterCacheKey) return;
    this.filterCacheKey = key;
    this.activeFilter = filter;
    this.invalidateCommonCache();
  }

  private invalidateCommonCache(): void {
    this.tasksLoaded = false;
    this.tasksPromise = null;
    this.statusHistory = null;
    this.statusHistoryPromise = null;
    this.statusHistoryMap.set(null);
    this.completedWorkByExecutorData.set(null);
    this.childTasksLoadedParents.clear();
  }

  private currentFilter(): CommonFilterParams | undefined {
    return this.activeFilter;
  }

  async boot(): Promise<void> {
    this.loading.set(true);
    this.loadError.set(null);
    try {
      await this.ensureManifest();
      this.loading.set(false);
    } catch (error) {
      const msg = error instanceof Error ? error.message : String(error);
      this.loadError.set(
        `Не удалось загрузить данные отчёта из API.\n\n${msg}\n\n` +
          'Проверьте PostgreSQL (migrate.bat, load_source.bat) и запустите report_server.py.',
      );
      this.loading.set(false);
      throw error;
    }
  }

  async ensureManifest(): Promise<void> {
    if (this.manifestLoaded) return;
    if (!this.manifestPromise) {
      this.manifestPromise = this.loadManifest();
    }
    return this.manifestPromise;
  }

  private async loadManifest(): Promise<void> {
    this.loadingMessage.set('Загрузка навигации…');
    const manifest = await this.api.getManifest();
    this.manifest.set(manifest);
    this.manifestLoaded = true;
  }

  async ensureTasks(): Promise<void> {
    if (this.tasksLoaded) return;
    if (!this.tasksPromise) {
      this.tasksPromise = this.loadTasks();
    }
    return this.tasksPromise;
  }

  async ensureTasksInMap(taskIds: number[]): Promise<void> {
    const missing = [...new Set(taskIds)].filter((id) => !this.taskMap()[id]);
    if (!missing.length) return;
    const tasks = await this.api.getTasksByIds(missing);
    this.mergeTasksIntoMap(tasks);
  }

  async ensureChildTasksInMap(parentId: number): Promise<void> {
    if (this.childTasksLoadedParents.has(parentId)) return;
    const children = await this.api.getChildTasks(parentId);
    this.childTasksLoadedParents.add(parentId);
    this.mergeTasksIntoMap(children);
  }

  private mergeTasksIntoMap(tasks: ReportTask[]): void {
    if (!tasks.length) return;
    this.taskMap.update((prev) => {
      const next = { ...prev };
      tasks.forEach((t) => {
        next[t.id] = t;
      });
      return next;
    });
  }

  private async loadTasks(): Promise<void> {
    const filter = this.currentFilter();
    const tasks = await this.api.getTasks(filter);
    const map: Record<number, ReportTask> = Object.fromEntries(tasks.map((t) => [t.id, t]));

    try {
      const structureTasks = await this.api.getStructureTasks(filter);
      structureTasks.forEach((t) => {
        map[t.id] = t;
      });
    } catch {
      /* optional */
    }

    this.allTasks.set(tasks);
    this.taskMap.set(map);

    const hierarchy = await this.api.getHierarchy(filter);
    this.indexHierarchyTasks(hierarchy.roots || [], map);
    this.taskMap.set({ ...map });
    this.tasksLoaded = true;
  }

  async loadForSection(sectionId: string): Promise<void> {
    const needs = sectionDataNeeds(sectionId);
    if (!needs.length) return;

    const existing = this.sectionPromises.get(sectionId);
    if (existing) return existing;

    const promise = this.loadSectionResources(sectionId, needs);
    this.sectionPromises.set(sectionId, promise);
    try {
      await promise;
    } finally {
      this.sectionPromises.delete(sectionId);
    }
  }

  private async loadSectionResources(
    sectionId: string,
    needs: ReturnType<typeof sectionDataNeeds>,
  ): Promise<void> {
    const token = ++this.sectionLoadToken;
    this.sectionLoading.set(sectionId);
    try {
      if (needs.includes('manager')) {
        this.sectionLoadingMessage.set('Загрузка отчёта руководителя…');
        await this.loadManager(sectionId);
      }
      if (needs.includes('tasks')) {
        this.sectionLoadingMessage.set('Загрузка задач…');
        await this.ensureTasks();
      }
      if (needs.includes('status-history')) {
        this.sectionLoadingMessage.set('Загрузка истории статусов…');
        await this.ensureStatusHistory();
      }
      if (needs.includes('completed-work-executors')) {
        this.sectionLoadingMessage.set('Загрузка отчёта по исполнителям…');
        const filter = this.currentFilter();
        if (filter) {
          await this.loadCompletedWorkExecutors(filter);
        }
      }
      if (needs.includes('completed-work-projects')) {
        this.sectionLoadingMessage.set('Загрузка отчёта по проектам…');
        await this.loadCompletedWorkProjects();
      }
      if (needs.includes('risks')) {
        this.sectionLoadingMessage.set('Загрузка рисков…');
        await this.loadRisks(sectionId);
      }
    } catch (error) {
      const msg = error instanceof Error ? error.message : String(error);
      this.loadError.set(`Не удалось загрузить раздел «${sectionId}».\n\n${msg}`);
      throw error;
    } finally {
      if (token === this.sectionLoadToken) {
        this.sectionLoading.set(null);
        this.sectionLoadingMessage.set('');
      }
    }
  }

  private async loadManager(sectionId: string): Promise<void> {
    const period = SECTION_MANAGER_PERIOD[sectionId] ?? 'week';
    const apiPeriod = period === 'month' ? 'month-current' : period;
    const resp = await this.api.getManager(apiPeriod);
    this.mergeManagerResponse(resp, apiPeriod);
  }

  async ensureManagerMonthPrev(): Promise<void> {
    if (this.managerData().manager_reports?.month_prev) return;
    const resp = await this.api.getManager('month-prev');
    this.mergeManagerResponse(resp, 'month-prev');
  }

  async loadCompletedWorkExecutors(filter: CommonFilterParams): Promise<void> {
    const resp = await this.api.getCompletedWorkExecutors(filter);
    this.completedWorkByExecutorData.set(resp.report);
    if (resp.filter_summary) {
      this.mergeReportMeta(resp.filter_summary);
    }
  }

  private async loadCompletedWorkProjects(): Promise<void> {
    const report = await this.api.getCompletedWorkProjects();
    this.completedWorkProjectsData.set(report);
  }

  private mergeManagerResponse(
    resp: {
      report?: ManagerReport;
      month_current?: ManagerReport;
      month_prev?: ManagerReport;
    },
    apiPeriod: string,
  ): void {
    const apply = (updater: (reports: NonNullable<AggregatesData['manager_reports']>) => void) => {
      this.managerData.update((prev) => {
        const manager_reports = { ...(prev.manager_reports ?? {}) };
        updater(manager_reports);
        return { ...prev, manager_reports };
      });
    };

    if (apiPeriod === 'month-current' && resp.report) {
      apply((reports) => {
        reports.month_current = resp.report!;
      });
      return;
    }
    if (apiPeriod === 'month-prev' && resp.report) {
      apply((reports) => {
        reports.month_prev = resp.report!;
      });
      return;
    }
    if (resp.month_current || resp.month_prev) {
      apply((reports) => {
        if (resp.month_current) reports.month_current = resp.month_current;
        if (resp.month_prev) reports.month_prev = resp.month_prev;
      });
      return;
    }
    if (resp.report) {
      apply((reports) => {
        reports.week = resp.report!;
      });
    }
  }

  private async loadRisks(sectionId: string): Promise<void> {
    const section = SECTION_RISKS_SECTION[sectionId];
    if (!section) return;
    const resp = await this.api.getRisks(section);

    this.risksData.update((prev) => {
      const full_export = { ...(prev.full_export ?? {}) };
      if (sectionId === 'debt-blocked' && resp.debt_blocked) {
        full_export.debt_blocked = resp.debt_blocked;
      } else if (resp.stale) {
        const stale = { ...(full_export.stale ?? {}) };
        const key = sectionId === 'stale-2w' ? 'days_14' : 'days_30';
        stale[key] = resp.stale;
        full_export.stale = stale;
      }
      return { ...prev, full_export };
    });
  }

  private indexHierarchyTasks(nodes: HierarchyData['roots'], map: Record<number, ReportTask>): void {
    nodes.forEach((node) => {
      if (!map[node.id]) {
        map[node.id] = {
          id: node.id,
          type: node.type,
          subject: node.subject,
          status: node.status,
          priority: '—',
          project: (node as { project?: string }).project || '—',
          author: '—',
          assignee: '—',
          developer: '—',
          technologist: '—',
          tester: '—',
          project_team: '—',
          parent_id: (node as { parent_id?: number | null }).parent_id ?? null,
          parent_subject: (node as { parent_subject?: string }).parent_subject || '—',
          created: '—',
          updated: '—',
          progress: 0,
          description: '',
          attachments: [],
          ancestors: [],
        } as ReportTask;
      }
      if (node.children?.length) this.indexHierarchyTasks(node.children, map);
    });
  }

  async ensureStatusHistory(): Promise<Record<string, StatusHistoryEntry[]>> {
    if (this.statusHistory) return this.statusHistory;
    if (!this.statusHistoryPromise) {
      this.statusHistoryPromise = this.loadStatusHistory();
    }
    return this.statusHistoryPromise;
  }

  private async loadStatusHistory(): Promise<Record<string, StatusHistoryEntry[]>> {
    const data = await this.api.getStatusHistory(this.currentFilter());
    this.statusHistory = data;
    this.statusHistoryMap.set(data);
    return data;
  }

  fetchStatusHistoryForTasks(taskIds: number[]): Promise<Record<string, StatusHistoryEntry[]>> {
    return this.api.getStatusHistoryByIds(taskIds);
  }

  fetchTaskActivitiesForTasks(taskIds: number[]): Promise<Record<string, TaskActivity[]>> {
    return this.api.getTaskActivitiesByIds(taskIds);
  }

  async loadWorkPackageRaw(taskId: number): Promise<unknown> {
    if (this.workPackageRawCache[taskId]) return this.workPackageRawCache[taskId];
    const data = await this.api.getWorkPackageRaw(taskId);
    this.workPackageRawCache[taskId] = data;
    return data;
  }

  mergeReportMeta(patch: Partial<ReportMeta>): void {
    this.reportMeta.update((prev) => ({ ...prev, ...patch }));
  }

  mergeSummaryMeta(patch: Partial<ReportMeta>): void {
    this.summaryMeta.update((prev) => ({ ...prev, ...patch }));
    this.mergeReportMeta(patch);
  }

  mergeGapsMeta(patch: Partial<ReportMeta>): void {
    this.gapsMeta.update((prev) => ({ ...prev, ...patch }));
    this.mergeReportMeta(patch);
  }

  mergeRatingsMeta(patch: Partial<ReportMeta>): void {
    this.ratingsMeta.update((prev) => ({ ...prev, ...patch }));
    this.mergeReportMeta(patch);
  }

  setRegressionsReport(role: string, report: RegressionReport): void {
    this.regressionsData.update((prev) => ({ ...prev, [role]: report }));
  }

  mergeRegressionsMeta(patch: Partial<ReportMeta>): void {
    this.mergeReportMeta(patch);
  }

  mergeStatusStatsBundle(partial: StatusStatsBundle): void {
    this.summaryStatusBundle.set({ ...this.summaryStatusBundle(), ...partial });
  }

  updateViolationsFiltered(v: ViolationsReport | null): void {
    this.gapsViolations.set(v);
  }

  /** Загружает все данные, нужные для полного HTML-экспорта. */
  async loadExportData(filter: CommonFilterParams): Promise<void> {
    await this.ensureManifest();
    this.setFilterParams(filter);
    const { mode, from, to } = filter;

    const [
      weekResp,
      monthCurrentResp,
      monthPrevResp,
      debtResp,
      stale2wResp,
      stale1mResp,
      completedWorkProjects,
      completedWorkExecutors,
      projectsResp,
      teamsResp,
      authorsResp,
      execResp,
      noDevResp,
      noTechResp,
      noTestResp,
      violationsResp,
      regTechResp,
      regDevResp,
      ratingTechResp,
      ratingDevResp,
      ratingTestResp,
      filterSummary,
    ] = await Promise.all([
      this.api.getManager('week'),
      this.api.getManager('month-current'),
      this.api.getManager('month-prev'),
      this.api.getRisks('debt-blocked'),
      this.api.getRisks('stale-2w'),
      this.api.getRisks('stale-1m'),
      this.api.getCompletedWorkProjects(),
      this.api.getCompletedWorkExecutors(filter),
      this.api.getSummary('projects', mode, from, to),
      this.api.getSummary('teams', mode, from, to),
      this.api.getSummary('authors', mode, from, to),
      this.api.getSummary('exec-projects', mode, from, to),
      this.api.getGaps('no-dev', mode, from, to),
      this.api.getGaps('no-tech', mode, from, to),
      this.api.getGaps('no-test', mode, from, to),
      this.api.getGaps('violations', mode, from, to),
      this.api.getRegressions('tech', mode, from, to),
      this.api.getRegressions('dev', mode, from, to),
      this.api.getRatings('tech', mode, from, to),
      this.api.getRatings('dev', mode, from, to),
      this.api.getRatings('test', mode, from, to),
      this.api.getFilterSummary(filter),
    ]);

    this.mergeManagerResponse(weekResp, 'week');
    this.mergeManagerResponse(monthCurrentResp, 'month-current');
    this.mergeManagerResponse(monthPrevResp, 'month-prev');

    this.risksData.update((prev) => {
      const full_export = { ...(prev.full_export ?? {}) };
      if (debtResp.debt_blocked) {
        full_export.debt_blocked = debtResp.debt_blocked;
      }
      const stale = { ...(full_export.stale ?? {}) };
      if (stale2wResp.stale) {
        stale.days_14 = stale2wResp.stale;
      }
      if (stale1mResp.stale) {
        stale.days_30 = stale1mResp.stale;
      }
      full_export.stale = stale;
      return { ...prev, full_export };
    });

    this.completedWorkProjectsData.set(completedWorkProjects);
    this.completedWorkByExecutorData.set(completedWorkExecutors.report);
    this.mergeStatusStatsBundle(this.extractStatusBundle(projectsResp));
    this.mergeStatusStatsBundle(this.extractStatusBundle(teamsResp));
    this.mergeStatusStatsBundle(this.extractStatusBundle(authorsResp));

    this.mergeSummaryMeta({
      ...(execResp['filter_summary'] as ReportMeta),
      executors_by_project: execResp['executors_by_project'] as ReportMeta['executors_by_project'],
      executors_by_type: execResp['executors_by_type'] as ReportMeta['executors_by_type'],
    });

    this.mergeGapsMeta({
      no_developer: noDevResp['report'] as ReportMeta['no_developer'],
      no_technologist: noTechResp['report'] as ReportMeta['no_technologist'],
      no_tester: noTestResp['report'] as ReportMeta['no_tester'],
    });
    this.updateViolationsFiltered(violationsResp['report'] as ViolationsReport);

    this.setRegressionsReport('tech', regTechResp.report);
    this.setRegressionsReport('dev', regDevResp.report);
    if (regTechResp.filter_summary) {
      this.mergeRegressionsMeta(regTechResp.filter_summary);
    }

    this.mergeRatingsMeta({
      ...(ratingTechResp.filter_summary ?? {}),
      [ratingTechResp.field]: ratingTechResp.rows,
      ...(ratingDevResp.filter_summary ?? {}),
      [ratingDevResp.field]: ratingDevResp.rows,
      ...(ratingTestResp.filter_summary ?? {}),
      [ratingTestResp.field]: ratingTestResp.rows,
    } as Partial<ReportMeta>);

    this.mergeReportMeta(filterSummary);
  }

  private extractStatusBundle(resp: Record<string, unknown>): StatusStatsBundle {
    const { section: _section, ...bundle } = resp;
    return bundle as StatusStatsBundle;
  }
}
