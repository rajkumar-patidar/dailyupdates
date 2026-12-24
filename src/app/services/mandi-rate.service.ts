import { HttpClient } from '@angular/common/http';
import { Injectable, inject, signal } from '@angular/core';
import { Observable, catchError, finalize, throwError } from 'rxjs';
import { MandiRate } from '../models/mandi-rate.model';

export type MandiMarket = 'neemuch' | 'mandsaur';

@Injectable({ providedIn: 'root' })
export class MandiRateService {
  private readonly http = inject(HttpClient);

  readonly loading = signal(false);
  readonly error = signal<string | null>(null);

  getRates(market: MandiMarket = 'neemuch'): Observable<MandiRate[]> {
    this.loading.set(true);
    this.error.set(null);

    const apiUrl = market === 'neemuch' ? '/api/mandi-rates' : '/api/mandsaur-rates';
    return this.http.get<MandiRate[]>(apiUrl).pipe(
      catchError((error: unknown) => {
        this.error.set('Rates could not be loaded. Check your connection and try again.');
        return throwError(() => error);
      }),
      finalize(() => this.loading.set(false)),
    );
  }
}