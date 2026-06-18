export interface ReportTask {
  id: number;
  type?: string;
  subject: string;
  status: string;
  priority?: string;
  project: string;
  author: string;
  assignee?: string;
  developer: string;
  technologist: string;
  tester: string;
  project_team?: string;
  parent_id?: number | null;
  parent_subject?: string;
  created: string;
  updated: string;
  created_ts?: string;
  last_status_changed?: string;
  last_status_changed_ts?: string;
  progress: number;
  start_date?: string;
  due_date?: string;
  description?: string;
  attachments?: string[];
  ancestors?: { id: number; type: string; subject: string }[];
}

export interface ManifestMeta {
  source: string;
  generated_at: string;
  total_tasks_all: number;
  tasks_without_status_history?: number;
  parent_optional_types?: string[];
  metrics_min_created_display?: string;
  stale_scope_days?: number;
}

export interface NavItem {
  id: string;
  title: string;
}

export interface NavGroup {
  label: string;
  collapsible?: boolean;
  collapsed?: boolean;
  items: NavItem[];
}

export interface HelpSection {
  section_id: string;
  title: string;
  steps: string[];
}

export interface Manifest {
  version: number;
  data_base: string;
  meta: ManifestMeta;
  sections: NavItem[];
  nav_groups: NavGroup[];
  help: HelpSection[];
  files: Record<string, string>;
}

export interface CountRow {
  name: string;
  count: number;
  task_ids: number[];
}

export interface UnassignedReport {
  total: number;
  rows: { project: string; count: number; task_ids: number[] }[];
}

export interface ViolationsReport {
  total: number;
  task_ids: number[];
  by_type: CountRow[];
  by_project: CountRow[];
}

export interface RegressionItem {
  id: number;
  project: string;
  subject: string;
  type: string;
  executor: string;
  from_status: string;
  to_status: string;
  changed_at: string;
}

export interface RegressionReport {
  role: string;
  rule: string;
  total: number;
  task_ids: number[];
  by_executor: CountRow[];
  by_project: CountRow[];
  items: RegressionItem[];
}

export interface RoleBuckets {
  planned: { count: number; task_ids: number[] };
  in_progress: { count: number; task_ids: number[] };
  done: { count: number; task_ids: number[] };
}

export interface ExecutorProjectRow {
  project: string;
  buckets: RoleBuckets;
}

export interface ExecutorRow {
  name: string;
  roles: string;
  total: number;
  task_ids: number[];
  buckets: RoleBuckets;
  projects: ExecutorProjectRow[];
}

export interface StatusStatsRow {
  name: string;
  counts: Record<string, number>;
  task_ids: Record<string, number[]>;
  total: number;
}

export interface RatingRow {
  rank: number;
  name: string;
  score: number;
  total: number;
  completed: number;
  in_progress: number;
  completion_rate: number;
  avg_progress: number;
  task_ids: number[];
}

export interface ReportMeta {
  total_tasks: number;
  projects_count: number;
  statuses_count: number;
  devs_count: number;
  techs_count: number;
  testers_count: number;
  in_filter_ids: number[];
  by_status: CountRow[];
  by_project: CountRow[];
  executors_by_project: ExecutorRow[];
  executors_by_type: Record<string, ExecutorRow[]>;
  no_developer: UnassignedReport;
  no_technologist: UnassignedReport;
  no_tester: UnassignedReport;
  rating_technologist: RatingRow[];
  rating_developer: RatingRow[];
  rating_tester: RatingRow[];
  completed_work_by_executor: CompletedWorkReport;
}

export interface CompletedWorkItem {
  id: number;
  subject: string;
}

export interface CompletedWorkReport {
  total: number;
  by_role: Record<string, { total: number; rows: CompletedWorkExecutorRow[] }>;
}

export interface CompletedWorkExecutorRow {
  name: string;
  totalTasks: number;
  task_ids: number[];
  projects: { project: string; items: CompletedWorkItem[]; task_ids?: number[] }[];
}

export interface CompletedWorkHierarchyLine {
  id: number;
  type: string;
  subject: string;
  depth: number;
  number: string;
  progress: number;
  start_date: string;
  due_date: string;
  task_count: number;
  task_ids: number[];
}

export interface CompletedWorkProjectRow {
  project: string;
  hierarchy: CompletedWorkHierarchyLine[];
  totalTasks: number;
  task_ids: number[];
}

export interface CompletedWorkByProjectReport {
  total: number;
  rows: CompletedWorkProjectRow[];
}

export interface ManagerReportSummary {
  no_developer: number;
  no_developer_ids: number[];
  no_developer_period?: number;
  no_developer_period_ids?: number[];
  no_technologist: number;
  no_technologist_ids: number[];
  no_technologist_period?: number;
  no_technologist_period_ids?: number[];
  no_tester: number;
  no_tester_ids: number[];
  no_tester_period?: number;
  no_tester_period_ids?: number[];
  debt_blocked: number;
  debt_blocked_ids: number[];
  debt_blocked_period?: number;
  debt_blocked_period_ids?: number[];
  violations_hierarchy: number;
  violations_hierarchy_ids: number[];
  violations_hierarchy_period?: number;
  violations_hierarchy_period_ids?: number[];
  regressions: number;
  regressions_ids: number[];
}

export type ManagerReportSummaryCounts = Pick<
  ManagerReportSummary,
  'no_developer' | 'no_technologist' | 'no_tester' | 'debt_blocked' | 'violations_hierarchy' | 'regressions'
>;

export type ManagerReportSummaryPrevious = ManagerReportSummaryCounts &
  Pick<
    ManagerReportSummary,
    | 'no_developer_ids'
    | 'no_technologist_ids'
    | 'no_tester_ids'
    | 'debt_blocked_ids'
    | 'violations_hierarchy_ids'
    | 'regressions_ids'
  >;

export interface ManagerReport {
  period: {
    label: string;
    from_display: string;
    to_display: string;
    reference: string;
  };
  summary: ManagerReportSummary;
  summary_previous?: ManagerReportSummaryPrevious | null;
  summary_previous_date?: string | null;
  stats_by_project: StatusStatsRow[];
  stale_by_project_2w: Record<string, { count: number; task_ids: number[] }>;
  stale_by_project_1m: Record<string, { count: number; task_ids: number[] }>;
  regressions?: {
    tech: RegressionReport;
    dev: RegressionReport;
  };
}

export interface StatusStatsBundle {
  from?: string;
  to?: string;
  by_project?: Record<string, StatusStatsRow[]>;
  by_project_team?: Record<string, StatusStatsRow[]>;
  by_author?: Record<string, StatusStatsRow[]>;
}

export interface DebtBlockedSlice {
  total: number;
  by_status: CountRow[];
  by_project: CountRow[];
  by_status_projects: CrossTabRow[];
  task_ids: number[];
}

export interface CrossTabRow {
  name?: string;
  status?: string;
  total: number;
  projects: { project: string; count: number; task_ids: number[] }[];
}

export interface StaleReport {
  total: number;
  task_ids: number[];
  reference_date: string;
  scope_from_date: string;
  cutoff_date: string;
  by_status_projects: CrossTabRow[];
}

export interface HierarchyNode {
  id: number;
  type: string;
  subject: string;
  status: string;
  project?: string;
  parent_id?: number | null;
  parent_subject?: string;
  task_count: number;
  task_ids: number[];
  children?: HierarchyNode[];
}

export interface HierarchyData {
  roots: HierarchyNode[];
  total_foundations?: number;
  total_stages?: number;
  total_functional?: number;
}

export interface AggregatesData {
  manager_reports?: {
    week?: ManagerReport;
    month_current?: ManagerReport;
    month_prev?: ManagerReport;
  };
  full_export?: {
    debt_blocked?: Record<string, DebtBlockedSlice>;
    stale?: { days_14?: StaleReport; days_30?: StaleReport };
  };
}

export type FilterMode = 'created' | 'status_changed';

export interface StatusHistoryEntry {
  changed_at: string;
  changed_at_iso?: string;
  from_status: string;
  to_status: string;
  assignee: string;
  assignee_simultaneous?: boolean;
  comment?: string;
}

export interface ActivityLine {
  field: string;
  from: string;
  to: string;
}

export interface TaskActivity {
  changed_at_display: string;
  user: string;
  comment?: string;
  lines?: ActivityLine[];
}

export type ModalMode = 'tasks' | 'directory' | 'task-detail';
