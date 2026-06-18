import { Component, Input, inject } from '@angular/core';

import { HelpModalService } from '../../core/services/help-modal.service';

@Component({
  selector: 'app-section-wrapper',
  standalone: true,
  templateUrl: './section-wrapper.component.html',
})
export class SectionWrapperComponent {
  private readonly helpModal = inject(HelpModalService);

  @Input({ required: true }) title!: string;
  @Input({ required: true }) desc!: string;
  @Input() helpSectionId = '';

  openHelp(): void {
    if (!this.helpSectionId) {
      return;
    }
    void this.helpModal.openSection(this.helpSectionId);
  }
}
