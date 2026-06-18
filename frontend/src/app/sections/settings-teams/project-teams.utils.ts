import {
  DevFuncRole,
  MemberRole,
  ParticipationType,
  ProjectTeam,
  ProjectTeamsData,
  TeamAssignment,
  TeamLead,
  TeamProject,
  TeamMember,
  RefPerson,
  DEV_FUNC_GROUP_LABELS,
  DEV_FUNC_ROLE_LABELS,
  DEV_FUNC_ROLES,
} from './project-teams.models';

export function emptyTeamLead(): TeamLead {
  return { full_name: '', openproject_login: '' };
}

export function emptyTeam(id: string, name: string): ProjectTeam {
  return {
    id,
    name,
    team_lead: emptyTeamLead(),
    projects: [],
    developers: [],
    technologists: [],
    testers: [],
    assignments: [],
  };
}

export function defaultTeamsData(): ProjectTeamsData {
  return {
    version: 1,
    updated_at: new Date().toISOString().slice(0, 10),
    description: 'Справочник проектных команд для отчётов и фильтрации по OpenProject',
    teams: [],
    available_projects: [],
    available_persons: [],
  };
}

function sortByName<T extends { name: string }>(items: T[]): T[] {
  return [...items].sort((a, b) => a.name.localeCompare(b.name, 'ru'));
}

/** Сравнение ФИО по фамилии (последнее слово), затем по полному имени. */
export function comparePersonsBySurname(a: string, b: string): number {
  const surname = (name: string) => {
    const parts = name.trim().split(/\s+/).filter(Boolean);
    return parts.length ? parts[parts.length - 1] : name;
  };
  const bySurname = surname(a).localeCompare(surname(b), 'ru');
  if (bySurname !== 0) return bySurname;
  return a.localeCompare(b, 'ru');
}

function sortByFullName(items: RefPerson[]): RefPerson[] {
  return [...items].sort((a, b) => comparePersonsBySurname(a.full_name, b.full_name));
}

function normalizeMember(raw: Partial<TeamMember> | string | null | undefined): TeamMember {
  if (typeof raw === 'string') {
    return { full_name: raw.trim(), active: true };
  }
  return {
    full_name: (raw?.full_name || '').trim(),
    active: raw?.active !== false,
  };
}

const DEV_FUNC_SET = new Set<DevFuncRole>(DEV_FUNC_ROLES);
const PARTICIPATION_SET = new Set<ParticipationType>(['primary', 'involved']);

function normalizeAssignment(raw: Partial<TeamAssignment>): TeamAssignment | null {
  const project_id = raw.project_id != null ? Number(raw.project_id) : NaN;
  const person_name = (raw.person_name || '').trim();
  const role = raw.role;
  if (Number.isNaN(project_id) || !person_name || !role) {
    return null;
  }
  const func_roles = (raw.func_roles || []).filter((r): r is DevFuncRole => DEV_FUNC_SET.has(r as DevFuncRole));
  let participation_type = raw.participation_type ?? null;
  if (participation_type && !PARTICIPATION_SET.has(participation_type)) {
    participation_type = null;
  }
  if (role !== 'developers') {
    return {
      project_id,
      role,
      person_name,
      func_roles: [],
      participation_type: null,
      active: raw.active !== false,
    };
  }
  return {
    project_id,
    role,
    person_name,
    func_roles,
    participation_type,
    active: raw.active !== false,
  };
}

export function normalizeTeam(raw: Partial<ProjectTeam>, idx: number): ProjectTeam {
  const lead: Partial<TeamLead> = raw.team_lead || {};
  const assignments = (raw.assignments || [])
    .map(normalizeAssignment)
    .filter((item): item is TeamAssignment => item != null);
  return {
    id: raw.id || `team-${idx + 1}`,
    name: raw.name || `Команда ${idx + 1}`,
    team_lead: {
      full_name: lead.full_name || '',
      short_name: lead.short_name || '',
      email: lead.email || '',
      openproject_login: lead.openproject_login || '',
    },
    projects: (raw.projects || []).map((project) => ({
      id: project.id,
      name: project.name || '',
      active: project.active !== false,
    })),
    developers: (raw.developers || []).map(normalizeMember).filter((m) => m.full_name),
    technologists: (raw.technologists || []).map(normalizeMember).filter((m) => m.full_name),
    testers: (raw.testers || []).map(normalizeMember).filter((m) => m.full_name),
    assignments,
  };
}

export function normalizeTeamsData(raw: Partial<ProjectTeamsData> | null): ProjectTeamsData {
  const data = raw && typeof raw === 'object' ? { ...defaultTeamsData(), ...raw } : defaultTeamsData();
  if (!Array.isArray(data.teams)) data.teams = [];
  data.teams = data.teams.map(normalizeTeam);
  if (!Array.isArray(data.available_projects)) data.available_projects = [];
  if (!Array.isArray(data.available_persons)) data.available_persons = [];
  data.available_projects = sortByName(
    data.available_projects
      .filter((project) => project?.id != null && project.name)
      .map((project) => ({ id: Number(project.id), name: project.name })),
  );
  data.available_persons = sortByFullName(
    data.available_persons
      .filter((person) => person?.id != null && person.full_name)
      .map((person) => ({
        id: Number(person.id),
        full_name: person.full_name,
        login: person.login || '',
      })),
  );
  return data;
}

/** Фамилия и инициалы по ref_person («Имя Отчество Фамилия» → «Пыжова А.Ю.»). */
export function formatShortName(fullName: string): string {
  const parts = fullName.trim().split(/\s+/).filter(Boolean);
  if (!parts.length) return '';
  if (parts.length === 1) return parts[0];
  const surname = parts[parts.length - 1];
  const initials = parts
    .slice(0, -1)
    .map((part) => `${part.charAt(0).toUpperCase()}.`)
    .join('');
  return `${surname} ${initials}`;
}

export function participationLabel(type: ParticipationType | null | undefined): string {
  if (type === 'primary') return 'осн.';
  if (type === 'involved') return 'привл.';
  return '';
}

export function participationTypeLabel(type: ParticipationType | null | undefined): string {
  if (type === 'primary') return 'Основной участник';
  if (type === 'involved') return 'Привлекаемый';
  return '—';
}

export function projectNameById(team: ProjectTeam, projectId: number): string {
  const fromPortfolio = team.projects.find((project) => project.id === projectId);
  if (fromPortfolio?.name) return fromPortfolio.name;
  return `#${projectId}`;
}

export function personAssignments(
  team: ProjectTeam,
  personName: string,
  role: MemberRole,
): TeamAssignment[] {
  return team.assignments.filter(
    (item) => item.active !== false && item.person_name === personName && item.role === role,
  );
}

function collectFuncRoles(assignments: TeamAssignment[]): DevFuncRole[] {
  const set = new Set<DevFuncRole>();
  for (const assignment of assignments) {
    if (!assignment.func_roles.length) {
      set.add('mappings');
      continue;
    }
    assignment.func_roles.forEach((role) => set.add(role));
  }
  return DEV_FUNC_ROLES.filter((role) => set.has(role));
}

function formatParticipationSummary(assignments: TeamAssignment[]): string {
  const types = new Set(
    assignments.map((item) => item.participation_type).filter((value): value is ParticipationType => !!value),
  );
  if (!types.size) return '—';
  const parts: string[] = [];
  if (types.has('primary')) parts.push('Основной участник');
  if (types.has('involved')) parts.push('Привлекаемый');
  return parts.join('; ');
}

function participationSortOrder(type: ParticipationType | null | undefined): number {
  return type === 'involved' ? 1 : 0;
}

function compareByParticipationThenName(a: TeamAssignment, b: TeamAssignment): number {
  const byParticipation =
    participationSortOrder(a.participation_type) - participationSortOrder(b.participation_type);
  if (byParticipation !== 0) return byParticipation;
  return comparePersonsBySurname(a.person_name, b.person_name);
}

function sortAssignmentsByParticipation(items: TeamAssignment[]): TeamAssignment[] {
  return [...items].sort(compareByParticipationThenName);
}

function compareMembersByParticipation(
  team: ProjectTeam,
  role: MemberRole,
  a: TeamMember,
  b: TeamMember,
): number {
  if (role === 'developers') {
    const aInvolved = isInvolvedPerson(team, role, a.full_name);
    const bInvolved = isInvolvedPerson(team, role, b.full_name);
    if (aInvolved !== bInvolved) return aInvolved ? 1 : -1;
  }
  return comparePersonsBySurname(a.full_name, b.full_name);
}

export function formatFuncRolesForDisplay(funcRoles: DevFuncRole[]): string {
  if (!funcRoles.length) return '—';
  return funcRoles.map((role) => DEV_FUNC_ROLE_LABELS[role]).join(', ');
}

export function formatFuncRolesLabel(funcRoles: DevFuncRole[]): string {
  return formatFuncRolesForDisplay(funcRoles);
}

export function isInvolvedAssignment(assignment: TeamAssignment): boolean {
  return assignment.role === 'developers' && assignment.participation_type === 'involved';
}

export function isInvolvedPerson(team: ProjectTeam, role: MemberRole, personName: string): boolean {
  if (role !== 'developers') return false;
  const assignments = personAssignments(team, personName, role);
  if (!assignments.length) return false;
  return assignments.every((item) => item.participation_type === 'involved');
}

export function formatPersonTooltip(
  team: ProjectTeam,
  personName: string,
  role: MemberRole,
): string {
  const assignments = personAssignments(team, personName, role);
  const projectNames = [
    ...new Set(assignments.map((item) => projectNameById(team, item.project_id))),
  ].sort((a, b) => a.localeCompare(b, 'ru'));

  const lines = [
    `ФИО: ${personName}`,
    `Проекты: ${projectNames.length ? projectNames.join(', ') : '—'}`,
  ];

  if (role === 'developers') {
    lines.push(`Функциональная роль: ${formatFuncRolesForDisplay(collectFuncRoles(assignments))}`);
    lines.push(`Тип участия: ${formatParticipationSummary(assignments)}`);
  }

  return lines.join('\n');
}

/** @deprecated используйте formatPersonTooltip */
export function formatAssignmentTooltip(team: ProjectTeam, assignment: TeamAssignment): string {
  return formatPersonTooltip(team, assignment.person_name, assignment.role);
}

export interface MatrixCellFuncGroup {
  funcRole: DevFuncRole;
  label: string;
  items: TeamAssignment[];
}

export type MatrixCellDisplay =
  | { mode: 'grouped'; groups: MatrixCellFuncGroup[] }
  | { mode: 'flat'; items: TeamAssignment[] };

function assignmentFuncRoles(item: TeamAssignment): DevFuncRole[] {
  if (item.func_roles.length) return item.func_roles;
  return ['mappings'];
}

export function matrixCellDisplay(
  team: ProjectTeam,
  projectId: number,
  role: MemberRole,
): MatrixCellDisplay {
  const items = sortAssignmentsByParticipation(cellAssignments(team, projectId, role));
  if (role !== 'developers') {
    return { mode: 'flat', items };
  }

  const grouped = new Map<DevFuncRole, TeamAssignment[]>();
  for (const item of items) {
    for (const funcRole of assignmentFuncRoles(item)) {
      const bucket = grouped.get(funcRole) ?? [];
      if (!bucket.some((row) => row.person_name === item.person_name)) {
        bucket.push(item);
      }
      grouped.set(funcRole, bucket);
    }
  }

  const groups = DEV_FUNC_ROLES.filter((funcRole) => grouped.has(funcRole)).map((funcRole) => ({
    funcRole,
    label: DEV_FUNC_GROUP_LABELS[funcRole],
    items: sortAssignmentsByParticipation(grouped.get(funcRole) ?? []),
  }));

  return { mode: 'grouped', groups };
}

export function formatAssignmentLine(assignment: TeamAssignment): string {
  const name = formatShortName(assignment.person_name);
  if (assignment.role !== 'developers') {
    return name;
  }
  const parts = [name];
  if (assignment.func_roles.length) {
    parts.push(formatFuncRolesForDisplay(assignment.func_roles));
  } else {
    parts.push(DEV_FUNC_ROLE_LABELS.mappings);
  }
  const partLabel = participationLabel(assignment.participation_type);
  if (partLabel) {
    parts.push(partLabel);
  }
  return parts.join(' · ');
}

export function assignmentKey(projectId: number, role: MemberRole, personName: string): string {
  return `${projectId}|${role}|${personName}`;
}

export function activeProjects(team: ProjectTeam): TeamProject[] {
  return team.projects.filter((project) => project.active !== false && project.name);
}

export function activeMembers(team: ProjectTeam, role: MemberRole): TeamMember[] {
  const members = team[role].filter((member) => member.active !== false && member.full_name);
  return [...members].sort((a, b) => compareMembersByParticipation(team, role, a, b));
}

export function cellAssignments(
  team: ProjectTeam,
  projectId: number,
  role: MemberRole,
): TeamAssignment[] {
  return team.assignments.filter(
    (item) => item.active !== false && item.project_id === projectId && item.role === role,
  );
}
