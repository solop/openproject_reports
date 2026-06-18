export interface TeamLead {
  full_name: string;
  short_name?: string;
  email?: string;
  openproject_login: string;
}

export interface TeamProject {
  id?: number;
  name: string;
  active: boolean;
}

export interface TeamMember {
  full_name: string;
  active: boolean;
}

export type DevFuncRole = 'front' | 'back' | 'dag' | 'mappings' | 'devops';
export type ParticipationType = 'primary' | 'involved';
export type MemberRole = 'developers' | 'technologists' | 'testers';

export interface TeamAssignment {
  project_id: number;
  role: MemberRole;
  person_name: string;
  func_roles: DevFuncRole[];
  participation_type: ParticipationType | null;
  active: boolean;
}

export interface ProjectTeam {
  id: string;
  name: string;
  team_lead: TeamLead;
  projects: TeamProject[];
  developers: TeamMember[];
  technologists: TeamMember[];
  testers: TeamMember[];
  assignments: TeamAssignment[];
}

export interface RefProject {
  id: number;
  name: string;
}

export interface RefPerson {
  id: number;
  full_name: string;
  login: string;
}

export interface ProjectTeamsData {
  version: number;
  updated_at: string;
  description: string;
  teams: ProjectTeam[];
  available_projects: RefProject[];
  available_persons: RefPerson[];
}

export type PickerKind = 'projects' | MemberRole;

export interface PickerItem {
  key: string;
  label: string;
}

export const PORTFOLIO_LABEL = 'Портфель проектов';

export const MEMBER_ROLE_LABELS: Record<MemberRole, string> = {
  developers: 'Разработчики',
  technologists: 'Технологи',
  testers: 'Тестировщики',
};

export const MEMBER_ROLES: MemberRole[] = ['technologists', 'developers', 'testers'];

export const DEV_FUNC_ROLES: DevFuncRole[] = ['front', 'back', 'dag', 'mappings', 'devops'];

export const DEV_FUNC_ROLE_LABELS: Record<DevFuncRole, string> = {
  front: 'Front',
  back: 'Back',
  dag: 'DAGs',
  mappings: 'Маппинги',
  devops: 'DevOps инженер',
};

/** Подписи групп в ячейках матрицы «Проект и роли». */
export const DEV_FUNC_GROUP_LABELS: Record<DevFuncRole, string> = {
  front: 'Front:',
  back: 'Back:',
  dag: 'DAGs:',
  mappings: 'Маппинги:',
  devops: 'DevOps инженер:',
};

export const PARTICIPATION_OPTIONS: { id: ParticipationType; label: string }[] = [
  { id: 'primary', label: 'Основной участник' },
  { id: 'involved', label: 'Привлекаемый' },
];

export const MAIN_TABS = [
  { id: 'matrix', label: 'Проект и роли' },
  { id: 'settings', label: 'Настройки' },
] as const;

export type MainTabId = (typeof MAIN_TABS)[number]['id'];
