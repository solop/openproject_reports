import { Component, Input } from '@angular/core';
import { statusBadgeClass } from '../../core/utils/report.utils';

@Component({
  selector: 'app-status-badge',
  standalone: true,
  template: `<span class="badge" [class]="badgeClass">{{ status }}</span>`,
})
export class StatusBadgeComponent {
  @Input({ required: true }) status = '';

  get badgeClass(): string {
    return statusBadgeClass(this.status);
  }
}
