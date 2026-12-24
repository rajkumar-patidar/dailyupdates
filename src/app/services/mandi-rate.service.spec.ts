import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { afterEach, beforeEach, describe, expect, it } from 'vitest';
import { MandiRateService } from './mandi-rate.service';

describe('MandiRateService', () => {
  let service: MandiRateService;
  let httpTesting: HttpTestingController;

  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [provideHttpClient(), provideHttpClientTesting()],
    });
    service = TestBed.inject(MandiRateService);
    httpTesting = TestBed.inject(HttpTestingController);
  });

  afterEach(() => httpTesting.verify());

  it('loads the configured API endpoint and clears its loading state', () => {
    let receivedRates = 0;
    service.getRates().subscribe((rates) => receivedRates = rates.length);

    expect(service.loading()).toBe(true);
    const request = httpTesting.expectOne('/api/mandi-rates');
    request.flush([{ id: 1 }]);

    expect(receivedRates).toBe(1);
    expect(service.loading()).toBe(false);
    expect(service.error()).toBeNull();
  });

  it('sets a readable error and clears loading after a failed request', () => {
    service.getRates().subscribe({ error: () => undefined });
    httpTesting.expectOne('/api/mandi-rates').flush('Unavailable', {
      status: 503,
      statusText: 'Service Unavailable',
    });

    expect(service.error()).toContain('Rates could not be loaded');
    expect(service.loading()).toBe(false);
  });

  it('loads Mandsaur rates from its separate API endpoint', () => {
    service.getRates('mandsaur').subscribe();
    httpTesting.expectOne('/api/mandsaur-rates').flush([]);
    expect(service.loading()).toBe(false);
  });
});