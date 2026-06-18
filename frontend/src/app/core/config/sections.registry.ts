export type SectionResource =
  | 'manager'
  | 'summary'
  | 'gaps'
  | 'risks'
  | 'regressions'
  | 'ratings'
  | 'tasks'
  | 'status-history'
  | 'completed-work-executors'
  | 'completed-work-projects';

export interface SectionRegistryItem {
  id: string;
  path: string;
  dataNeeds: SectionResource[];
  apiSection?: string;
  managerPeriod?: string;
  risksSection?: string;
  regressionsRole?: string;
  ratingRole?: string;
}

export const SECTION_REGISTRY: Record<string, SectionRegistryItem> = {
  'report-week': { id: 'report-week', path: 'report-week', dataNeeds: ['manager'], managerPeriod: 'week' },
  'report-month': { id: 'report-month', path: 'report-month', dataNeeds: ['manager'], managerPeriod: 'month' },
  projects: { id: 'projects', path: 'projects', dataNeeds: ['summary'], apiSection: 'projects' },
  teams: { id: 'teams', path: 'teams', dataNeeds: ['summary'], apiSection: 'teams' },
  authors: { id: 'authors', path: 'authors', dataNeeds: ['summary'], apiSection: 'authors' },
  'exec-projects': {
    id: 'exec-projects',
    path: 'exec-projects',
    dataNeeds: ['summary'],
    apiSection: 'exec-projects',
  },
  'completed-work': { id: 'completed-work', path: 'completed-work', dataNeeds: ['completed-work-executors'] },
  'completed-work-projects': {
    id: 'completed-work-projects',
    path: 'completed-work-projects',
    dataNeeds: ['completed-work-projects'],
  },
  'no-dev': {
    id: 'no-dev',
    path: 'no-dev',
    dataNeeds: ['gaps'],
    apiSection: 'no-dev',
  },
  'no-tech': {
    id: 'no-tech',
    path: 'no-tech',
    dataNeeds: ['gaps'],
    apiSection: 'no-tech',
  },
  'no-test': {
    id: 'no-test',
    path: 'no-test',
    dataNeeds: ['gaps'],
    apiSection: 'no-test',
  },
  violations: { id: 'violations', path: 'violations', dataNeeds: ['gaps'], apiSection: 'violations' },
  'debt-blocked': {
    id: 'debt-blocked',
    path: 'debt-blocked',
    dataNeeds: ['risks'],
    risksSection: 'debt-blocked',
  },
  'stale-2w': { id: 'stale-2w', path: 'stale-2w', dataNeeds: ['risks'], risksSection: 'stale-2w' },
  'stale-1m': { id: 'stale-1m', path: 'stale-1m', dataNeeds: ['risks'], risksSection: 'stale-1m' },
  'regressions-tech': {
    id: 'regressions-tech',
    path: 'regressions-tech',
    dataNeeds: ['regressions'],
    regressionsRole: 'tech',
  },
  'regressions-dev': {
    id: 'regressions-dev',
    path: 'regressions-dev',
    dataNeeds: ['regressions'],
    regressionsRole: 'dev',
  },
  'rating-tech': {
    id: 'rating-tech',
    path: 'rating-tech',
    dataNeeds: ['ratings'],
    ratingRole: 'tech',
  },
  'rating-dev': {
    id: 'rating-dev',
    path: 'rating-dev',
    dataNeeds: ['ratings'],
    ratingRole: 'dev',
  },
  'rating-test': {
    id: 'rating-test',
    path: 'rating-test',
    dataNeeds: ['ratings'],
    ratingRole: 'test',
  },
  help: { id: 'help', path: 'help', dataNeeds: [] },
  'settings-teams': { id: 'settings-teams', path: 'settings-teams', dataNeeds: [] },
};

export function sectionConfig(sectionId: string): SectionRegistryItem | undefined {
  return SECTION_REGISTRY[sectionId];
}

export const SECTION_MANAGER_PERIOD = Object.fromEntries(
  Object.entries(SECTION_REGISTRY)
    .filter(([, value]) => value.managerPeriod)
    .map(([key, value]) => [key, value.managerPeriod]),
) as Partial<Record<string, string>>;

export const SECTION_RISKS_SECTION = Object.fromEntries(
  Object.entries(SECTION_REGISTRY)
    .filter(([, value]) => value.risksSection)
    .map(([key, value]) => [key, value.risksSection]),
) as Partial<Record<string, string>>;

export const SECTION_RATING_ROLE = Object.fromEntries(
  Object.entries(SECTION_REGISTRY)
    .filter(([, value]) => value.ratingRole)
    .map(([key, value]) => [key, value.ratingRole]),
) as Partial<Record<string, string>>;

export const SECTION_REGRESSIONS_ROLE = Object.fromEntries(
  Object.entries(SECTION_REGISTRY)
    .filter(([, value]) => value.regressionsRole)
    .map(([key, value]) => [key, value.regressionsRole]),
) as Partial<Record<string, string>>;

export function sectionDataNeeds(sectionId: string): SectionResource[] {
  return sectionConfig(sectionId)?.dataNeeds ?? [];
}

export function sectionApiSection(sectionId: string): string | undefined {
  return sectionConfig(sectionId)?.apiSection;
}

export function sectionIdFromUrl(url: string): string {
  const path = url.split('?')[0].replace(/^\//, '').replace(/\/$/, '');
  return path || 'report-week';
}
