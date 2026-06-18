import { downloadBlob, escapeHtml, exportDateStamp } from '../../core/utils/html-export.utils';

import { MEMBER_ROLE_LABELS, MEMBER_ROLES, ProjectTeam } from './project-teams.models';
import {
  activeProjects,
  formatShortName,
  matrixCellDisplay,
} from './project-teams.utils';

function formatMatrixCellHtml(team: ProjectTeam, projectId: number, role: (typeof MEMBER_ROLES)[number]): string {
  const display = matrixCellDisplay(team, projectId, role);

  if (display.mode === 'flat') {
    if (!display.items.length) return '—';
    return display.items.map((item) => escapeHtml(item.person_name)).join(', ');
  }

  const lines = display.groups.map((group) => {
    const names = group.items.map((item) => escapeHtml(item.person_name)).join(', ');
    return `${escapeHtml(group.label)} ${names}`;
  });

  return lines.length ? lines.join('<br/>') : '—';
}

function buildTeamMatrixTableHtml(team: ProjectTeam): string {
  const projects = activeProjects(team);
  const parts = [
    '<table border="1" cellspacing="0" cellpadding="4">',
    '<thead><tr>',
    '<th>Проект</th>',
    ...MEMBER_ROLES.map((role) => `<th>${escapeHtml(MEMBER_ROLE_LABELS[role])}</th>`),
    '</tr></thead>',
    '<tbody>',
  ];

  if (!projects.length) {
    parts.push('<tr><td colspan="4">Портфель проектов пуст.</td></tr>');
  } else {
    for (const project of projects) {
      parts.push(
        '<tr>',
        `<td>${escapeHtml(project.name)}</td>`,
        ...MEMBER_ROLES.map(
          (role) => `<td>${formatMatrixCellHtml(team, project.id!, role)}</td>`,
        ),
        '</tr>',
      );
    }
  }

  parts.push('</tbody></table>');
  return parts.join('');
}

export function exportProjectTeamsMatrixExcel(teams: ProjectTeam[], updatedAt: string): void {
  const parts = [
    '<html><head><meta charset="utf-8"></head><body>',
    '<h2>Проектные команды · Проект и роли</h2>',
    `<p>Обновлено: <strong>${escapeHtml(updatedAt || '—')}</strong></p>`,
  ];

  if (!teams.length) {
    parts.push('<p>Нет проектных команд.</p>');
  } else {
    for (const team of teams) {
      parts.push(`<h3>${escapeHtml(team.name)}</h3>`);
      if (team.team_lead.full_name) {
        parts.push(
          `<p>Руководитель: ${escapeHtml(formatShortName(team.team_lead.full_name))} (${escapeHtml(team.team_lead.full_name)})</p>`,
        );
      }
      parts.push(buildTeamMatrixTableHtml(team));
    }
  }

  parts.push('</body></html>');

  const blob = new Blob(['\ufeff', parts.join('')], {
    type: 'application/vnd.ms-excel;charset=utf-8',
  });
  downloadBlob(blob, `project-teams-matrix-${exportDateStamp()}.xls`);
}
