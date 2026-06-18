import { Component, computed, inject } from '@angular/core';
import { ActivatedRoute } from '@angular/router';
import { RatingRow } from '../../core/models/report.models';
import { ReportDataService } from '../../core/services/report-data.service';
import { ReportFilterService } from '../../core/services/report-filter.service';
import { exportRatingHtml } from '../../core/utils/section-html-export.utils';
import { RatingTableComponent } from '../../shared/rating-table/rating-table.component';
import { SectionWrapperComponent } from '../section-wrapper/section-wrapper.component';

type RatingField = 'rating_technologist' | 'rating_developer' | 'rating_tester';

const RATING_HELP_IDS: Record<RatingField, string> = {
  rating_technologist: 'rating-tech',
  rating_developer: 'rating-dev',
  rating_tester: 'rating-test',
};

@Component({
  selector: 'app-rating-section',
  standalone: true,
  imports: [SectionWrapperComponent, RatingTableComponent],
  templateUrl: './rating-section.component.html',
})
export class RatingSectionComponent {
  private readonly route = inject(ActivatedRoute);
  private readonly data = inject(ReportDataService);
  private readonly filter = inject(ReportFilterService);

  readonly ratingField = this.route.snapshot.data['ratingField'] as RatingField;
  readonly helpSectionId = RATING_HELP_IDS[this.ratingField];
  readonly title = this.route.snapshot.data['title'] as string;
  readonly baseDesc = this.route.snapshot.data['desc'] as string;

  readonly desc = computed(() => {
    const fd = this.filter.filterDesc();
    return fd ? `${this.baseDesc} ${fd}` : this.baseDesc;
  });

  readonly rows = computed((): RatingRow[] => {
    const meta = this.data.ratingsMeta();
    return meta[this.ratingField] ?? [];
  });

  readonly canExport = computed(() => this.data.ratingsMeta() != null);

  exportHtml(): void {
    exportRatingHtml(this.title, this.rows(), this.filter.filterDesc());
  }
}
