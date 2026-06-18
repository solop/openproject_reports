import { Component, computed, HostListener, inject, OnInit, signal } from '@angular/core';

import { FormsModule } from '@angular/forms';

import { ProjectTeamsApiClient } from '../../core/api/project-teams-api.client';

import { TabBarComponent } from '../../shared/tab-bar/tab-bar.component';

import { SectionWrapperComponent } from '../section-wrapper/section-wrapper.component';

import {

  DevFuncRole,

  MAIN_TABS,

  MEMBER_ROLE_LABELS,

  MEMBER_ROLES,

  MemberRole,

  ParticipationType,

  PickerKind,

  PickerItem,

  PORTFOLIO_LABEL,

  ProjectTeam,

  ProjectTeamsData,

  TeamAssignment,

  TeamProject,

  DEV_FUNC_ROLES,

  PARTICIPATION_OPTIONS,

  DEV_FUNC_ROLE_LABELS,

  MainTabId,

} from './project-teams.models';

import { exportProjectTeamsMatrixExcel } from './project-teams-export.utils';

import {

  activeMembers,

  activeProjects,

  assignmentKey,

  cellAssignments,

  comparePersonsBySurname,

  defaultTeamsData,

  emptyTeam,

  formatAssignmentLine,

  formatPersonTooltip,

  formatShortName,

  isInvolvedAssignment,

  isInvolvedPerson,

  matrixCellDisplay,

  normalizeTeamsData,

} from './project-teams.utils';



interface CellEditorState {

  teamIndex: number;

  projectId: number;

  role: MemberRole;

}



interface MemberProjectsEditorState {

  teamIndex: number;

  role: MemberRole;

  personName: string;

}



@Component({

  selector: 'app-settings-teams',

  standalone: true,

  imports: [SectionWrapperComponent, TabBarComponent, FormsModule],

  templateUrl: './settings-teams.component.html',

})

export class SettingsTeamsComponent implements OnInit {

  private readonly api = inject(ProjectTeamsApiClient);

  private readonly loginByName = new Map<string, string>();



  readonly title = 'Проектные команды';

  readonly desc =

    'Портфель проектов, состав команд и матрица «проект × роль». Хранится в PostgreSQL (nsi).';

  readonly mainTabs = MAIN_TABS.map((tab) => ({ id: tab.id, label: tab.label }));

  readonly memberRoles = MEMBER_ROLES;

  readonly memberRoleLabels = MEMBER_ROLE_LABELS;

  readonly portfolioLabel = PORTFOLIO_LABEL;

  readonly devFuncRoles = DEV_FUNC_ROLES;

  readonly devFuncRoleLabels = DEV_FUNC_ROLE_LABELS;

  readonly participationOptions = PARTICIPATION_OPTIONS;

  readonly formatShortName = formatShortName;

  readonly formatAssignmentLine = formatAssignmentLine;
  readonly formatPersonTooltip = formatPersonTooltip;
  readonly isInvolvedAssignment = isInvolvedAssignment;
  readonly isInvolvedPerson = isInvolvedPerson;
  readonly matrixCellDisplay = matrixCellDisplay;

  readonly activeProjects = activeProjects;
  readonly activeMembers = activeMembers;
  readonly cellAssignments = cellAssignments;
  readonly assignmentKey = assignmentKey;

  readonly activeTab = signal<MainTabId>('matrix');

  readonly metaUpdatedAt = signal('');

  readonly teams = signal<ProjectTeam[]>([]);

  readonly availableProjects = signal<{ id: number; name: string }[]>([]);

  readonly availablePersons = signal<{ id: number; full_name: string; login: string }[]>([]);

  readonly statusText = signal('');

  readonly statusKind = signal<'ok' | 'err' | ''>('');

  readonly saving = signal(false);

  readonly matrixLoading = signal(false);

  readonly matrixLoadError = signal('');

  readonly settingsTeamId = signal('');

  readonly settingsTeamTabs = computed(() =>
    this.teams().map((team) => ({ id: team.id, label: team.name })),
  );

  readonly sortedAvailablePersons = computed(() =>
    [...this.availablePersons()].sort((a, b) => comparePersonsBySurname(a.full_name, b.full_name)),
  );

  readonly canExportMatrix = computed(
    () => this.activeTab() === 'matrix' && !this.matrixLoading() && this.teams().length > 0,
  );

  readonly pickerOpen = signal(false);

  readonly pickerKind = signal<PickerKind | null>(null);

  readonly pickerTeamIndex = signal<number | null>(null);

  readonly pickerDraft = signal<Set<string>>(new Set());

  readonly pickerFilter = signal('');



  readonly cellEditorOpen = signal(false);

  readonly cellEditor = signal<CellEditorState | null>(null);

  readonly cellEditorDraft = signal<TeamAssignment[]>([]);



  readonly memberProjectsOpen = signal(false);

  readonly memberProjectsEditor = signal<MemberProjectsEditorState | null>(null);

  readonly memberProjectsDraft = signal<Set<number>>(new Set());

  readonly memberProjectsFuncRoles = signal<DevFuncRole[]>([]);

  readonly memberProjectsParticipation = signal<ParticipationType | null>('primary');



  async ngOnInit(): Promise<void> {

    await this.load();

  }



  @HostListener('document:keydown.escape')

  onEscape(): void {

    if (this.cellEditorOpen()) {

      this.closeCellEditor();

      return;

    }

    if (this.memberProjectsOpen()) {

      this.closeMemberProjectsEditor();

      return;

    }

    if (this.pickerOpen()) {

      this.closePicker();

    }

  }



  async load(options?: { silent?: boolean }): Promise<void> {

    try {

      const raw = await this.api.getTeams<Partial<ProjectTeamsData>>();

      this.applyTeamsData(normalizeTeamsData(raw));

      if (!options?.silent) {

        this.setStatus('', '');

      }

    } catch {

      if (options?.silent) {

        throw new Error('Не удалось загрузить команды из API');

      }

      const data = defaultTeamsData();

      data.teams.push(emptyTeam('team-1', 'Новая команда 1'));

      this.applyTeamsData(data);

      this.setStatus('Не удалось загрузить команды из API — создан новый шаблон.', 'err');

    }

  }



  async onMainTabChange(id: string): Promise<void> {

    const tabId = id as MainTabId;

    this.activeTab.set(tabId);

    if (tabId === 'matrix') {

      await this.reloadMatrixFromDb();

    }

  }



  exportMatrixExcel(): void {
    exportProjectTeamsMatrixExcel(this.teams(), this.metaUpdatedAt());
  }

  async reloadMatrixFromDb(): Promise<void> {

    this.matrixLoading.set(true);

    this.matrixLoadError.set('');

    try {

      await this.load({ silent: true });

    } catch {

      this.matrixLoadError.set('Не удалось загрузить актуальные данные из базы.');

    } finally {

      this.matrixLoading.set(false);

    }

  }



  settingsTeam(): ProjectTeam | null {

    const id = this.settingsTeamId();

    return this.teams().find((team) => team.id === id) ?? null;

  }



  settingsTeamIndex(): number {

    const id = this.settingsTeamId();

    return this.teams().findIndex((team) => team.id === id);

  }



  onSettingsTeamTabChange(id: string): void {

    this.settingsTeamId.set(id);

  }



  addTeam(): void {

    const nextTeams = [...this.teams()];

    const n = nextTeams.length + 1;

    const id = `team-${Date.now()}`;

    nextTeams.push(emptyTeam(id, `Новая команда ${n}`));

    this.teams.set(nextTeams);

    this.settingsTeamId.set(id);

  }



  removeTeam(index: number): void {

    const nextTeams = [...this.teams()];

    if (nextTeams.length <= 1) {

      this.setStatus('Нельзя удалить единственную команду.', 'err');

      return;

    }

    const [removed] = nextTeams.splice(index, 1);

    this.teams.set(nextTeams);

    if (removed && this.settingsTeamId() === removed.id) {

      this.settingsTeamId.set(nextTeams[0]?.id ?? '');

    }

  }



  updateTeamName(index: number, name: string): void {

    const nextTeams = [...this.teams()];

    nextTeams[index] = { ...nextTeams[index], name };

    this.teams.set(nextTeams);

  }



  teamLeadLogin(team: ProjectTeam): string {

    if (team.team_lead.openproject_login) return team.team_lead.openproject_login;

    return this.loginByName.get(team.team_lead.full_name) || '';

  }



  setTeamLead(teamIndex: number, fullName: string): void {

    const nextTeams = [...this.teams()];

    nextTeams[teamIndex] = {

      ...nextTeams[teamIndex],

      team_lead: {

        full_name: fullName,

        openproject_login: this.loginByName.get(fullName) || '',

      },

    };

    this.teams.set(nextTeams);

  }



  selectedProjectsCount(team: ProjectTeam): number {

    return activeProjects(team).length;

  }



  badgeClass(kind: PickerKind): string {

    if (kind === 'projects') return 'badge-blue';

    if (kind === 'developers') return 'badge-green';

    if (kind === 'technologists') return 'badge-yellow';

    return 'badge-red';

  }



  pickerTitle(): string {

    const kind = this.pickerKind();

    if (kind === 'projects') return PORTFOLIO_LABEL;

    if (kind) return this.memberRoleLabels[kind];

    return '';

  }



  pickerItems(): PickerItem[] {

    const kind = this.pickerKind();

    if (!kind) return [];

    if (kind === 'projects') {

      return this.availableProjects().map((project) => ({

        key: String(project.id),

        label: project.name,

      }));

    }

    return [...this.availablePersons()]
      .sort((a, b) => comparePersonsBySurname(a.full_name, b.full_name))
      .map((person) => ({

      key: person.full_name,

      label: formatShortName(person.full_name),

    }));

  }



  filteredPickerItems(): PickerItem[] {

    const q = this.pickerFilter().trim().toLowerCase();

    const items = this.pickerItems();

    if (!q) return items;

    return items
      .filter(
        (item) => item.label.toLowerCase().includes(q) || item.key.toLowerCase().includes(q),
      )
      .sort((a, b) => comparePersonsBySurname(a.key, b.key));

  }



  openPicker(teamIndex: number, kind: PickerKind): void {

    const team = this.teams()[teamIndex];

    const draft = new Set<string>();

    if (kind === 'projects') {

      activeProjects(team).forEach((project) => {

        if (project.id != null) draft.add(String(project.id));

      });

    } else {

      activeMembers(team, kind).forEach((member) => draft.add(member.full_name));

    }

    this.pickerTeamIndex.set(teamIndex);

    this.pickerKind.set(kind);

    this.pickerDraft.set(draft);

    this.pickerFilter.set('');

    this.pickerOpen.set(true);

  }



  closePicker(): void {

    this.pickerOpen.set(false);

    this.pickerKind.set(null);

    this.pickerTeamIndex.set(null);

    this.pickerDraft.set(new Set());

    this.pickerFilter.set('');

  }



  isPickerItemSelected(key: string): boolean {

    return this.pickerDraft().has(key);

  }



  togglePickerItem(key: string, checked: boolean): void {

    const next = new Set(this.pickerDraft());

    if (checked) next.add(key);

    else next.delete(key);

    this.pickerDraft.set(next);

  }



  selectAllPickerItems(): void {

    this.pickerDraft.set(new Set(this.pickerItems().map((item) => item.key)));

  }



  clearPickerItems(): void {

    this.pickerDraft.set(new Set());

  }



  applyPicker(): void {

    const teamIndex = this.pickerTeamIndex();

    const kind = this.pickerKind();

    if (teamIndex == null || !kind) {

      this.closePicker();

      return;

    }

    const selected = [...this.pickerDraft()];

    if (kind === 'projects') {

      const ids = selected.map((key) => Number(key)).filter((id) => !Number.isNaN(id));

      this.setProjects(teamIndex, ids);

    } else {

      this.setMembers(teamIndex, kind, selected);

    }

    this.closePicker();

  }



  setProjects(teamIndex: number, projectIds: number[]): void {

    const projectsCatalog = this.availableProjects();

    const ids = [...new Set(projectIds)];

    const nextTeams = [...this.teams()];

    const team = nextTeams[teamIndex];

    const idSet = new Set(ids);

    const keptAssignments = team.assignments.filter((item) => idSet.has(item.project_id));

    nextTeams[teamIndex] = {

      ...team,

      projects: ids.map((id) => {

        const project = projectsCatalog.find((item) => item.id === id);

        return { id, name: project?.name || '', active: true };

      }),

      assignments: keptAssignments,

    };

    this.teams.set(nextTeams);

  }



  setMembers(teamIndex: number, role: MemberRole, names: string[]): void {

    const unique = [...new Set(names.map((name) => name.trim()).filter(Boolean))];

    const nextTeams = [...this.teams()];

    const team = nextTeams[teamIndex];

    const nameSet = new Set(unique);

    const keptAssignments = team.assignments.filter(

      (item) => item.role !== role || nameSet.has(item.person_name),

    );

    nextTeams[teamIndex] = {

      ...team,

      [role]: unique.map((full_name) => ({ full_name, active: true })),

      assignments: keptAssignments,

    };

    this.teams.set(nextTeams);

  }



  openMemberProjectsEditor(teamIndex: number, role: MemberRole, personName: string): void {

    const team = this.teams()[teamIndex];

    const draft = new Set<number>();

    team.assignments

      .filter((item) => item.role === role && item.person_name === personName && item.active !== false)

      .forEach((item) => draft.add(item.project_id));

    const sample = team.assignments.find(

      (item) => item.role === role && item.person_name === personName,

    );

    this.memberProjectsEditor.set({ teamIndex, role, personName });

    this.memberProjectsDraft.set(draft);

    this.memberProjectsFuncRoles.set(role === 'developers' ? [...(sample?.func_roles ?? [])] : []);

    this.memberProjectsParticipation.set(

      role === 'developers' ? sample?.participation_type ?? 'primary' : null,

    );

    this.memberProjectsOpen.set(true);

  }



  closeMemberProjectsEditor(): void {

    this.memberProjectsOpen.set(false);

    this.memberProjectsEditor.set(null);

    this.memberProjectsDraft.set(new Set());

    this.memberProjectsFuncRoles.set([]);

    this.memberProjectsParticipation.set('primary');

  }



  memberProjectsPortfolio(): TeamProject[] {

    const editor = this.memberProjectsEditor();

    if (!editor) return [];

    return activeProjects(this.teams()[editor.teamIndex]);

  }



  isMemberProjectSelected(projectId: number): boolean {

    return this.memberProjectsDraft().has(projectId);

  }



  toggleMemberProject(projectId: number, checked: boolean): void {

    const next = new Set(this.memberProjectsDraft());

    if (checked) next.add(projectId);

    else next.delete(projectId);

    this.memberProjectsDraft.set(next);

  }



  selectAllMemberProjects(): void {

    this.memberProjectsDraft.set(new Set(this.memberProjectsPortfolio().map((p) => p.id!)));

  }



  clearMemberProjects(): void {

    this.memberProjectsDraft.set(new Set());

  }



  toggleMemberFuncRole(role: DevFuncRole, checked: boolean): void {

    const next = new Set(this.memberProjectsFuncRoles());

    if (checked) next.add(role);

    else next.delete(role);

    this.memberProjectsFuncRoles.set([...next]);

  }



  isMemberFuncRoleSelected(role: DevFuncRole): boolean {

    return this.memberProjectsFuncRoles().includes(role);

  }



  applyMemberProjectsEditor(): void {

    const editor = this.memberProjectsEditor();

    if (!editor) {

      this.closeMemberProjectsEditor();

      return;

    }

    const { teamIndex, role, personName } = editor;

    const selectedIds = this.memberProjectsDraft();

    const nextTeams = [...this.teams()];

    const team = nextTeams[teamIndex];

    const other = team.assignments.filter(

      (item) => !(item.role === role && item.person_name === personName),

    );

    const funcRoles = role === 'developers' ? this.memberProjectsFuncRoles() : [];

    const participation =

      role === 'developers' ? this.memberProjectsParticipation() : null;

    const created: TeamAssignment[] = [...selectedIds].map((project_id) => ({

      project_id,

      role,

      person_name: personName,

      func_roles: [...funcRoles],

      participation_type: participation,

      active: true,

    }));

    nextTeams[teamIndex] = { ...team, assignments: [...other, ...created] };

    this.teams.set(nextTeams);

    this.closeMemberProjectsEditor();

  }



  openCellEditor(teamIndex: number, projectId: number, role: MemberRole): void {

    const team = this.teams()[teamIndex];

    this.cellEditor.set({ teamIndex, projectId, role });

    this.cellEditorDraft.set(

      cellAssignments(team, projectId, role).map((item) => ({ ...item })),

    );

    this.cellEditorOpen.set(true);

  }



  closeCellEditor(): void {

    this.cellEditorOpen.set(false);

    this.cellEditor.set(null);

    this.cellEditorDraft.set([]);

  }



  cellEditorRoster(): { full_name: string }[] {

    const editor = this.cellEditor();

    if (!editor) return [];

    return activeMembers(this.teams()[editor.teamIndex], editor.role);

  }



  cellEditorProjectName(): string {

    const editor = this.cellEditor();

    if (!editor) return '';

    const team = this.teams()[editor.teamIndex];

    return activeProjects(team).find((p) => p.id === editor.projectId)?.name ?? '';

  }



  cellEditorTitle(): string {

    const editor = this.cellEditor();

    if (!editor) return '';

    return `${this.cellEditorProjectName()} · ${this.memberRoleLabels[editor.role]}`;

  }



  isPersonInCellDraft(personName: string): boolean {

    return this.cellEditorDraft().some((item) => item.person_name === personName);

  }



  cellDraftForPerson(personName: string): TeamAssignment | undefined {

    return this.cellEditorDraft().find((item) => item.person_name === personName);

  }



  toggleCellPerson(personName: string, checked: boolean): void {

    const editor = this.cellEditor();

    if (!editor) return;

    let draft = [...this.cellEditorDraft()];

    if (checked) {

      if (!draft.some((item) => item.person_name === personName)) {

        draft.push({

          project_id: editor.projectId,

          role: editor.role,

          person_name: personName,

          func_roles: editor.role === 'developers' ? [] : [],

          participation_type: editor.role === 'developers' ? 'primary' : null,

          active: true,

        });

      }

    } else {

      draft = draft.filter((item) => item.person_name !== personName);

    }

    this.cellEditorDraft.set(draft);

  }



  toggleCellFuncRole(personName: string, funcRole: DevFuncRole, checked: boolean): void {

    this.cellEditorDraft.update((draft) =>

      draft.map((item) => {

        if (item.person_name !== personName) return item;

        const roles = new Set(item.func_roles);

        if (checked) roles.add(funcRole);

        else roles.delete(funcRole);

        return { ...item, func_roles: [...roles] };

      }),

    );

  }



  setCellParticipation(personName: string, value: ParticipationType | null): void {

    this.cellEditorDraft.update((draft) =>

      draft.map((item) =>

        item.person_name === personName ? { ...item, participation_type: value } : item,

      ),

    );

  }



  applyCellEditor(): void {

    const editor = this.cellEditor();

    if (!editor) {

      this.closeCellEditor();

      return;

    }

    const { teamIndex, projectId, role } = editor;

    const nextTeams = [...this.teams()];

    const team = nextTeams[teamIndex];

    const other = team.assignments.filter(

      (item) => !(item.project_id === projectId && item.role === role),

    );

    nextTeams[teamIndex] = {

      ...team,

      assignments: [...other, ...this.cellEditorDraft()],

    };

    this.teams.set(nextTeams);

    this.closeCellEditor();

  }



  async save(): Promise<void> {

    this.saving.set(true);

    this.setStatus('Сохранение…', '');

    const payload = normalizeTeamsData({

      version: 1,

      updated_at: new Date().toISOString().slice(0, 10),

      description: defaultTeamsData().description,

      teams: this.teams(),

      available_projects: this.availableProjects(),

      available_persons: this.availablePersons(),

    });

    try {

      const res = await this.api.saveTeams<{ ok?: boolean; error?: string }>(payload);

      if (!res.ok) throw new Error(res.error || 'Ошибка сохранения');

      await this.load();

      this.setStatus('Сохранено в базе данных', 'ok');

    } catch (error) {

      const msg = error instanceof Error ? error.message : String(error);

      this.setStatus(`Ошибка сохранения: ${msg}. Запустите report_server.py.`, 'err');

    } finally {

      this.saving.set(false);

    }

  }



  private applyTeamsData(data: ProjectTeamsData): void {

    if (!data.teams.length) {

      data.teams.push(emptyTeam('team-1', 'Новая команда 1'));

    }

    this.metaUpdatedAt.set(data.updated_at);

    this.teams.set(data.teams);

    this.availableProjects.set(data.available_projects);

    this.availablePersons.set(data.available_persons);

    this.loginByName.clear();

    data.available_persons.forEach((person) => {

      if (person.login) this.loginByName.set(person.full_name, person.login);

    });

    const firstId = data.teams[0]?.id ?? '';

    if (!this.settingsTeamId() || !data.teams.some((team) => team.id === this.settingsTeamId())) {

      this.settingsTeamId.set(firstId);

    }

  }



  private setStatus(text: string, kind: 'ok' | 'err' | ''): void {

    this.statusText.set(text);

    this.statusKind.set(kind);

  }

}


