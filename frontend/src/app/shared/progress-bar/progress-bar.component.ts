import { Component, Input } from '@angular/core';

@Component({
  selector: 'app-progress-bar',
  standalone: true,
  template: `
    <div class="progress-inline" [class.progress-inline--stacked]="!inline">
      <div class="progress-bar">
        <div class="progress-fill" [style.width.%]="value"></div>
      </div>
      <span class="progress-pct">{{ value }}%</span>
    </div>
  `,
  styles: [
    `
      .progress-inline {
        display: flex;
        align-items: center;
        gap: 8px;
        white-space: nowrap;
      }
      .progress-inline--stacked {
        flex-direction: column;
        align-items: stretch;
        gap: 4px;
      }
      .progress-pct {
        font-size: 0.86rem;
        line-height: 1;
      }
    `,
  ],
})
export class ProgressBarComponent {
  @Input() value = 0;
  @Input() inline = false;
}
