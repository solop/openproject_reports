import { Injectable, inject, signal } from '@angular/core';

import { ReportDataService } from './report-data.service';

@Injectable({ providedIn: 'root' })
export class HelpModalService {
  private readonly data = inject(ReportDataService);

  readonly open = signal(false);
  readonly title = signal('Справка');
  readonly steps = signal<string[]>([]);

  async openSection(sectionId: string): Promise<void> {
    await this.data.ensureManifest();
    const section = this.data.manifest()?.help?.find((item) => item.section_id === sectionId);
    if (!section) {
      return;
    }
    this.title.set(section.title);
    this.steps.set(section.steps);
    this.open.set(true);
  }

  close(): void {
    this.open.set(false);
  }
}
