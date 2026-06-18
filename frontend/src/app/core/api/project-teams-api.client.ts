import { Injectable, inject } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { firstValueFrom } from 'rxjs';

@Injectable({ providedIn: 'root' })
export class ProjectTeamsApiClient {
  private readonly http = inject(HttpClient);

  getTeams<T>(): Promise<T> {
    return firstValueFrom(this.http.get<T>('/api/project-teams'));
  }

  saveTeams<T>(payload: unknown): Promise<T> {
    return firstValueFrom(this.http.post<T>('/api/project-teams', payload));
  }
}
