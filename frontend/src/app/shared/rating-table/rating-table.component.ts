import { Component, Input } from '@angular/core';
import { RatingRow } from '../../core/models/report.models';
import { TaskCountLinkComponent } from '../task-count-link/task-count-link.component';

@Component({
  selector: 'app-rating-table',
  standalone: true,
  imports: [TaskCountLinkComponent],
  templateUrl: './rating-table.component.html',
})
export class RatingTableComponent {
  @Input({ required: true }) rows!: RatingRow[];

  rankClass(rank: number): string {
    return rank <= 3 ? `rank-${rank}` : '';
  }
}
