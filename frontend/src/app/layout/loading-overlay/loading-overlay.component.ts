import { Component, inject } from '@angular/core';
import { ReportDataService } from '../../core/services/report-data.service';

@Component({
  selector: 'app-loading-overlay',
  standalone: true,
  templateUrl: './loading-overlay.component.html',
})
export class LoadingOverlayComponent {
  readonly data = inject(ReportDataService);
}
