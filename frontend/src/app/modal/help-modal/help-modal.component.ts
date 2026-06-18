import { Component, HostListener, inject } from '@angular/core';

import { HelpModalService } from '../../core/services/help-modal.service';
import { HelpContentComponent } from '../../shared/help-content/help-content.component';

@Component({
  selector: 'app-help-modal',
  standalone: true,
  imports: [HelpContentComponent],
  templateUrl: './help-modal.component.html',
})
export class HelpModalComponent {
  readonly help = inject(HelpModalService);

  @HostListener('document:keydown.escape')
  onEscape(): void {
    if (this.help.open()) {
      this.help.close();
    }
  }

  onOverlayClick(event: MouseEvent): void {
    if ((event.target as HTMLElement).id === 'help-modal-overlay') {
      this.help.close();
    }
  }

  close(): void {
    this.help.close();
  }
}
