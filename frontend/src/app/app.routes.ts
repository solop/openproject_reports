import { Routes } from '@angular/router';

import { ReportShellComponent } from './layout/report-shell/report-shell.component';

import {
  METRICS_MIN_CREATED_DISPLAY,
  NO_DEV_SECTION_DESC,
  NO_TECH_SECTION_DESC,
} from './core/constants/report.constants';



export const routes: Routes = [

  {

    path: '',

    component: ReportShellComponent,

    children: [

      { path: '', redirectTo: 'report-week', pathMatch: 'full' },

      {

        path: 'report-week',

        loadComponent: () =>

          import('./sections/report-week/manager-report-section.component').then(

            (m) => m.ManagerReportSectionComponent,

          ),

      },

      {

        path: 'report-month',

        loadComponent: () =>

          import('./sections/report-month/report-month-section.component').then(

            (m) => m.ReportMonthSectionComponent,

          ),

      },

      {

        path: 'projects',

        loadComponent: () =>

          import('./sections/summary-status/summary-status.component').then((m) => m.SummaryStatusComponent),

        data: {

          groupField: 'project',

          rowHeader: 'Проект',

          title: 'Проекты × статусы',

          desc: 'Матрица статусов за период фильтра в разрезе проекта.',

          helpSectionId: 'projects',

        },

      },

      {

        path: 'teams',

        loadComponent: () =>

          import('./sections/summary-status/summary-status.component').then((m) => m.SummaryStatusComponent),

        data: {

          groupField: 'project_team',

          rowHeader: 'Команда',

          title: 'Проектные команды × статусы',

          desc: 'Матрица статусов за период фильтра в разрезе проектной команды.',

          helpSectionId: 'teams',

        },

      },

      {

        path: 'authors',

        loadComponent: () =>

          import('./sections/summary-status/summary-status.component').then((m) => m.SummaryStatusComponent),

        data: {

          groupField: 'author',

          rowHeader: 'Автор',

          title: 'Авторы × статусы',

          desc: 'Матрица статусов за период фильтра в разрезе автора.',

          helpSectionId: 'authors',

        },

      },

      {

        path: 'exec-projects',

        loadComponent: () =>

          import('./sections/exec-projects/summary-executors.component').then((m) => m.SummaryExecutorsComponent),

      },

      {

        path: 'completed-work',

        loadComponent: () =>

          import('./sections/completed-work/completed-work.component').then((m) => m.CompletedWorkComponent),

      },

      {

        path: 'completed-work-projects',

        loadComponent: () =>

          import('./sections/completed-work-projects/completed-work-projects.component').then(

            (m) => m.CompletedWorkProjectsComponent,

          ),

      },

      {

        path: 'no-dev',

        loadComponent: () =>

          import('./sections/unassigned/unassigned-section.component').then((m) => m.UnassignedSectionComponent),

        data: {

          field: 'no_developer',

          title: 'Без разработчика',

          desc: NO_DEV_SECTION_DESC,

        },

      },

      {

        path: 'no-tech',

        loadComponent: () =>

          import('./sections/unassigned/unassigned-section.component').then((m) => m.UnassignedSectionComponent),

        data: {

          field: 'no_technologist',

          title: 'Без технолога',

          desc: NO_TECH_SECTION_DESC,

        },

      },

      {

        path: 'no-test',

        loadComponent: () =>

          import('./sections/unassigned/unassigned-section.component').then((m) => m.UnassignedSectionComponent),

        data: {

          field: 'no_tester',

          title: 'Без тестировщика',

          desc: 'Пустой «Тестировщик»; статусы: «На проверке», «Выполнена».',

        },

      },

      {

        path: 'violations',

        loadComponent: () =>

          import('./sections/violations/violations.component').then((m) => m.ViolationsComponent),

      },

      {

        path: 'debt-blocked',

        loadComponent: () =>

          import('./sections/debt-blocked/debt-blocked.component').then((m) => m.DebtBlockedComponent),

      },

      {

        path: 'stale-2w',

        loadComponent: () =>

          import('./sections/stale-status/stale-status.component').then((m) => m.StaleStatusComponent),

        data: {

          staleKey: 'days_14',

          title: 'Без смены статуса > 2 нед.',

          desc: `Без смены статуса > 2 нед.; только задачи, созданные с ${METRICS_MIN_CREATED_DISPLAY}; последняя смена за год; без «Выполнена»; без истории — не учитываются.`,

        },

      },

      {

        path: 'stale-1m',

        loadComponent: () =>

          import('./sections/stale-status/stale-status.component').then((m) => m.StaleStatusComponent),

        data: {

          staleKey: 'days_30',

          title: 'Без смены статуса > 1 мес.',

          desc: `Без смены статуса > 1 мес.; только задачи, созданные с ${METRICS_MIN_CREATED_DISPLAY}; те же правила и окно в 1 год, порог 30 дней.`,

        },

      },

      {

        path: 'regressions-tech',

        loadComponent: () =>

          import('./sections/regressions/regressions-section.component').then(

            (m) => m.RegressionsSectionComponent,

          ),

        data: {

          regressionsRole: 'tech',

          title: 'Регрессии по технологам',

          executorCol: 'Технолог',

          desc:

            'Обратные переходы статуса по вине технолога: «Требования определены», «Запланирована к реализации» или «В разработке» → «Подготовка требований».',

        },

      },

      {

        path: 'regressions-dev',

        loadComponent: () =>

          import('./sections/regressions/regressions-section.component').then(

            (m) => m.RegressionsSectionComponent,

          ),

        data: {

          regressionsRole: 'dev',

          title: 'Регрессии по разработчикам',

          executorCol: 'Разработчик',

          desc: 'Обратный переход статуса: «На проверке» → «В разработке».',

        },

      },

      {

        path: 'rating-tech',

        loadComponent: () =>

          import('./sections/rating-section/rating-section.component').then((m) => m.RatingSectionComponent),

        data: {

          ratingField: 'rating_technologist',

          title: 'Рейтинг технологов',

          desc: 'Рейтинг по полю Технолог (завершённость, прогресс, объём).',

        },

      },

      {

        path: 'rating-dev',

        loadComponent: () =>

          import('./sections/rating-section/rating-section.component').then((m) => m.RatingSectionComponent),

        data: {

          ratingField: 'rating_developer',

          title: 'Рейтинг разработчиков',

          desc: 'Рейтинг по полю Разработчик.',

        },

      },

      {

        path: 'rating-test',

        loadComponent: () =>

          import('./sections/rating-section/rating-section.component').then((m) => m.RatingSectionComponent),

        data: {

          ratingField: 'rating_tester',

          title: 'Рейтинг тестировщиков',

          desc: 'Рейтинг по полю Тестировщик.',

        },

      },

      {

        path: 'help',

        loadComponent: () => import('./sections/help/help.component').then((m) => m.HelpComponent),

      },

      {

        path: 'settings-teams',

        loadComponent: () =>

          import('./sections/settings-teams/settings-teams.component').then((m) => m.SettingsTeamsComponent),

      },

    ],

  },

  { path: '**', redirectTo: 'report-week' },

];

