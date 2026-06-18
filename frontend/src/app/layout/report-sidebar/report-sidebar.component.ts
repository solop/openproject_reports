import { Component, inject, signal } from '@angular/core';
import { RouterLink, RouterLinkActive } from '@angular/router';
import { ReportDataService } from '../../core/services/report-data.service';
import { NavGroup } from '../../core/models/report.models';

@Component({
  selector: 'app-report-sidebar',
  standalone: true,
  imports: [RouterLink, RouterLinkActive],
  templateUrl: './report-sidebar.component.html',
})
export class ReportSidebarComponent {
  readonly data = inject(ReportDataService);

  private readonly collapsedGroups = signal<Record<number, boolean>>({});

  navGroups(): NavGroup[] {
    return this.data.manifest()?.nav_groups ?? [];
  }

  isCollapsed(index: number, group: NavGroup): boolean {
    const overrides = this.collapsedGroups();
    if (index in overrides) return overrides[index];
    return !!group.collapsed;
  }

  toggleGroup(index: number, group: NavGroup): void {
    if (!group.collapsible) return;
    const current = this.isCollapsed(index, group);
    this.collapsedGroups.update((m) => ({ ...m, [index]: !current }));
  }

  expandGroupForActive(index: number): void {
    this.collapsedGroups.update((m) => ({ ...m, [index]: false }));
  }

  onNavClick(index: number): void {
    this.expandGroupForActive(index);
  }
}
