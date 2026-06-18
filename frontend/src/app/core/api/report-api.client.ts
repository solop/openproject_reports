import { Injectable, inject } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { firstValueFrom } from 'rxjs';

import {
  CompletedWorkByProjectReport,
  CompletedWorkReport,
  DebtBlockedSlice,
  HierarchyData,
  ManagerReport,
  Manifest,
  RegressionReport,
  ReportMeta,
  ReportTask,
  StaleReport,
  StatusHistoryEntry,
  TaskActivity,
} from '../models/report.models';
import { FilterMode } from '../models/report.models';

export interface CommonFilterParams {
  mode: FilterMode;
  from: string;
  to: string;
}

@Injectable({ providedIn: 'root' })
export class ReportApiClient {
  private readonly http = inject(HttpClient);

  getManifest(): Promise<Manifest> {
    return this.get('/api/report/manifest');
  }

  getTasks(filter?: CommonFilterParams): Promise<ReportTask[]> {
    return this.get(`/api/report/common/tasks${this.filterQuery(filter)}`);
  }

  getStructureTasks(filter?: CommonFilterParams): Promise<ReportTask[]> {
    return this.get(`/api/report/common/structure-tasks${this.filterQuery(filter)}`);
  }

  getHierarchy(filter?: CommonFilterParams): Promise<HierarchyData> {
    return this.get(`/api/report/common/hierarchy${this.filterQuery(filter)}`);
  }

  getTasksByIds(taskIds: number[]): Promise<ReportTask[]> {
    if (!taskIds.length) return Promise.resolve([]);
    const ids = taskIds.join(',');
    return this.get(`/api/report/common/tasks?ids=${encodeURIComponent(ids)}`);
  }

  getChildTasks(parentId: number): Promise<ReportTask[]> {
    return this.get(`/api/report/common/tasks?parent_id=${parentId}`);
  }

  getStatusHistoryByIds(taskIds: number[]): Promise<Record<string, StatusHistoryEntry[]>> {
    if (!taskIds.length) return Promise.resolve({});
    const ids = taskIds.join(',');
    return this.get(`/api/report/common/status-history?ids=${encodeURIComponent(ids)}`);
  }

  getTaskActivitiesByIds(taskIds: number[]): Promise<Record<string, TaskActivity[]>> {
    if (!taskIds.length) return Promise.resolve({});
    const ids = taskIds.join(',');
    return this.get(`/api/report/common/task-activities?ids=${encodeURIComponent(ids)}`);
  }

  getManager(period: string): Promise<{
    report?: ManagerReport;
    month_current?: ManagerReport;
    month_prev?: ManagerReport;
  }> {
    return this.get(`/api/report/manager?period=${encodeURIComponent(period)}`);
  }

  getRisks(section: string): Promise<{
    debt_blocked?: Record<string, DebtBlockedSlice>;
    stale?: StaleReport;
  }> {
    return this.get(`/api/report/risks?section=${encodeURIComponent(section)}`);
  }

  getStatusHistory(filter?: CommonFilterParams): Promise<Record<string, StatusHistoryEntry[]>> {
    return this.get(`/api/report/common/status-history${this.filterQuery(filter)}`);
  }

  getTaskActivities(filter?: CommonFilterParams): Promise<Record<string, TaskActivity[]>> {
    return this.get(`/api/report/common/task-activities${this.filterQuery(filter)}`);
  }

  getWorkPackageRaw(taskId: number): Promise<unknown> {
    return this.get(`/api/report/common/work-packages/${taskId}`);
  }

  getSummary(section: string, mode: string, from: string, to: string): Promise<Record<string, unknown>> {
    return this.get(
      `/api/report/summary?section=${encodeURIComponent(section)}` +
        `&mode=${encodeURIComponent(mode)}&from=${from}&to=${to}`,
    );
  }

  getGaps(section: string, mode: string, from: string, to: string): Promise<Record<string, unknown>> {
    return this.get(
      `/api/report/gaps?section=${encodeURIComponent(section)}` +
        `&mode=${encodeURIComponent(mode)}&from=${from}&to=${to}`,
    );
  }

  getRatings(role: string, mode: string, from: string, to: string): Promise<{
    field: keyof ReportMeta;
    rows: ReportMeta[keyof ReportMeta];
    filter_summary?: ReportMeta;
  }> {
    return this.get(
      `/api/report/ratings?role=${encodeURIComponent(role)}` +
        `&mode=${encodeURIComponent(mode)}&from=${from}&to=${to}`,
    );
  }

  getRegressions(role: string, mode: string, from: string, to: string): Promise<{
    role: string;
    report: RegressionReport;
    filter_summary?: ReportMeta;
  }> {
    return this.get(
      `/api/report/regressions?role=${encodeURIComponent(role)}` +
        `&mode=${encodeURIComponent(mode)}&from=${from}&to=${to}`,
    );
  }

  getCompletedWorkProjects(): Promise<CompletedWorkByProjectReport> {
    return this.get('/api/report/completed-work/projects');
  }

  getCompletedWorkExecutors(filter: CommonFilterParams): Promise<{
    report: CompletedWorkReport;
    filter_summary?: ReportMeta;
  }> {
    return this.get(`/api/report/completed-work/executors${this.filterQuery(filter)}`);
  }

  getFilterSummary(filter: CommonFilterParams): Promise<ReportMeta> {
    return this.get(`/api/report/common/filter-summary${this.filterQuery(filter)}`);
  }

  private filterQuery(filter?: CommonFilterParams): string {
    if (!filter?.from || !filter.to) return '';
    return (
      `?mode=${encodeURIComponent(filter.mode)}` +
      `&from=${encodeURIComponent(filter.from)}` +
      `&to=${encodeURIComponent(filter.to)}`
    );
  }

  private get<T>(path: string): Promise<T> {
    return firstValueFrom(this.http.get<T>(path));
  }
}
