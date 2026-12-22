import { HttpClient } from '@angular/common/http';
import { Injectable, inject, signal } from '@angular/core';
import { Observable, catchError, finalize, throwError } from 'rxjs';
import { MandiRate } from '../models/mandi-rate.model';

@Injectable({ providedIn: 'root' })
export class MandiRateService {
  private readonly apiUrl = '/api/mandi-rates';
  private readonly http = inject(HttpClient);

  readonly loading = signal(false);
  readonly error = signal<string | null>(null);

  getRates(): Observable<MandiRate[]> {
    this.loading.set(true);
    this.error.set(null);

    return this.http.get<MandiRate[]>(this.apiUrl).pipe(
      catchError((error: unknown) => {
        this.error.set('Rates could not be loaded. Check your connection and try again.');
        return throwError(() => error);
      }),
      finalize(() => this.loading.set(false)),
    );
  }
}