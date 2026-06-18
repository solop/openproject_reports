import { Component, inject, OnInit, signal } from '@angular/core';
import { RouterOutlet } from '@angular/router';
import { ReportDataService } from './core/services/report-data.service';
import { LoadingOverlayComponent } from './layout/loading-overlay/loading-overlay.component';

@Component({
  selector: 'app-root',
  imports: [RouterOutlet, LoadingOverlayComponent],
  templateUrl: './app.component.html',
  host: {
    id: 'app-root',
    '[class.ready]': 'ready()',
  },
})
export class AppComponent implements OnInit {
  private readonly data = inject(ReportDataService);

  readonly ready = signal(false);

  async ngOnInit(): Promise<void> {
    try {
      await this.data.boot();
      this.ready.set(true);
    } catch {
      /* load error shown in overlay */
    }
  }
}
