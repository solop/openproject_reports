import { COMPLETED_WORK_ROLE_TABS } from '../constants/report.constants';

import { CompletedWorkExecutorRow, CompletedWorkReport } from '../models/report.models';

import { escapeHtml } from './html-export.utils';



function downloadBlob(blob: Blob, filename: string): void {

  const url = URL.createObjectURL(blob);

  const anchor = document.createElement('a');

  anchor.href = url;

  anchor.download = filename;

  anchor.click();

  URL.revokeObjectURL(url);

}



function exportDateStamp(): string {

  const now = new Date();

  const pad = (n: number) => String(n).padStart(2, '0');

  return `${now.getFullYear()}-${pad(now.getMonth() + 1)}-${pad(now.getDate())}`;

}



function taskCountLabel(count: number): string {

  const mod10 = count % 10;

  const mod100 = count % 100;

  if (mod10 === 1 && mod100 !== 11) return `${count} задача`;

  if (mod10 >= 2 && mod10 <= 4 && (mod100 < 10 || mod100 >= 20)) return `${count} задачи`;

  return `${count} задач`;

}



function buildGroupedWorkCell(row: CompletedWorkExecutorRow): string {

  const parts: string[] = [];

  for (const proj of row.projects) {

    parts.push(`<p><strong>${escapeHtml(proj.project)}</strong></p>`);

    parts.push('<ul>');

    for (const item of proj.items) {

      parts.push(`<li>#${item.id} — ${escapeHtml(item.subject)}</li>`);

    }

    parts.push('</ul>');

  }

  return parts.join('');

}



/** Таблица по исполнителям: flat — одна строка на задачу; grouped — как в UI (ФИО один раз на исполнителя). */

export function buildCompletedWorkRoleTableHtml(

  rows: CompletedWorkExecutorRow[],

  options: { grouped?: boolean } = {},

): string {

  const grouped = options.grouped ?? false;



  if (grouped) {

    const parts = [

      '<table>',

      '<thead><tr>',

      '<th>Исполнитель</th>',

      '<th>Выполненная работа</th>',

      '</tr></thead>',

      '<tbody>',

    ];



    if (!rows.length) {

      parts.push('<tr><td colspan="2">Нет данных.</td></tr>');

    } else {

      for (const row of rows) {

        parts.push(

          '<tr>',

          `<td>${escapeHtml(row.name)}<br><small>${escapeHtml(taskCountLabel(row.totalTasks))}</small></td>`,

          `<td>${buildGroupedWorkCell(row)}</td>`,

          '</tr>',

        );

      }

    }



    parts.push('</tbody></table>');

    return parts.join('');

  }



  const parts = [

    '<table>',

    '<thead><tr>',

    '<th>Исполнитель</th>',

    '<th>Проект</th>',

    '<th>ID</th>',

    '<th>Выполненная работа</th>',

    '</tr></thead>',

    '<tbody>',

  ];



  if (!rows.length) {

    parts.push('<tr><td colspan="4">Нет данных.</td></tr>');

  } else {

    for (const row of rows) {

      for (const proj of row.projects) {

        for (const item of proj.items) {

          parts.push(

            '<tr>',

            `<td>${escapeHtml(row.name)}</td>`,

            `<td>${escapeHtml(proj.project)}</td>`,

            `<td>${item.id}</td>`,

            `<td>${escapeHtml(item.subject)}</td>`,

            '</tr>',

          );

        }

      }

    }

  }



  parts.push('</tbody></table>');

  return parts.join('');

}



export function exportCompletedWorkTxt(report: CompletedWorkReport, filterDesc: string): void {

  const lines: string[] = ['Отчет по исполнителям', ''];

  if (filterDesc) {

    lines.push(filterDesc, '');

  }

  lines.push(`Всего уникальных задач: ${report.total}`, '');



  for (const tab of COMPLETED_WORK_ROLE_TABS) {

    const roleData = report.by_role?.[tab.role];

    lines.push(`=== ${tab.label} (${tab.role}) ===`);

    lines.push(`Уникальных задач: ${roleData?.total ?? 0}`, '');

    if (!roleData?.rows?.length) {

      lines.push('Нет данных.', '');

      continue;

    }

    for (const row of roleData.rows) {

      lines.push(`${row.name} (${row.totalTasks} задач)`);

      for (const proj of row.projects) {

        lines.push(`  ${proj.project}`);

        for (const item of proj.items) {

          lines.push(`    #${item.id} — ${item.subject}`);

        }

      }

      lines.push('');

    }

  }



  const blob = new Blob([lines.join('\r\n')], { type: 'text/plain;charset=utf-8' });

  downloadBlob(blob, `completed-work-${exportDateStamp()}.txt`);

}



export function exportCompletedWorkExcel(report: CompletedWorkReport, filterDesc: string): void {

  const parts: string[] = [

    '<html><head><meta charset="utf-8"></head><body>',

    '<h2>Отчет по исполнителям</h2>',

  ];

  if (filterDesc) {

    parts.push(`<p>${escapeHtml(filterDesc)}</p>`);

  }

  parts.push(`<p>Всего уникальных задач: <strong>${report.total}</strong></p>`);



  for (const tab of COMPLETED_WORK_ROLE_TABS) {

    const roleData = report.by_role?.[tab.role];

    parts.push(`<h3>${escapeHtml(tab.label)} (${escapeHtml(tab.role)})</h3>`);

    parts.push(`<p>Уникальных задач: <strong>${roleData?.total ?? 0}</strong></p>`);

    if (!roleData?.rows?.length) {

      parts.push('<p>Нет данных.</p>');

      continue;

    }

    parts.push(buildCompletedWorkRoleTableHtml(roleData.rows));

  }



  parts.push('</body></html>');

  const blob = new Blob(['\ufeff', parts.join('')], {

    type: 'application/vnd.ms-excel;charset=utf-8',

  });

  downloadBlob(blob, `completed-work-${exportDateStamp()}.xls`);

}

