import { Component, EventEmitter, Input, Output } from '@angular/core';

export interface TabBarItem {
  id: string;
  label: string;
}

@Component({
  selector: 'app-tab-bar',
  standalone: true,
  templateUrl: './tab-bar.component.html',
})
export class TabBarComponent {
  @Input({ required: true }) tabs!: TabBarItem[];
  @Input({ required: true }) activeTab!: string;
  @Output() tabChange = new EventEmitter<string>();

  selectTab(id: string): void {
    if (id !== this.activeTab) {
      this.tabChange.emit(id);
    }
  }
}
