import { Component, Input } from '@angular/core';

@Component({
  selector: 'app-help-content',
  standalone: true,
  template: `
    <ol class="help-steps">
      @for (step of steps; track $index) {
        <li>{{ step }}</li>
      }
    </ol>
  `,
})
export class HelpContentComponent {
  @Input({ required: true }) steps: string[] = [];
}
