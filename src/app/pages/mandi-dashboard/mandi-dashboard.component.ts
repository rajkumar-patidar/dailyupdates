import { AfterViewInit, Component, ViewChild, computed, effect, inject, signal } from '@angular/core';
import { MatButtonModule } from '@angular/material/button';
import { MatFormFieldModule } from '@angular/material/form-field';
import { MatIconModule } from '@angular/material/icon';
import { MatInputModule } from '@angular/material/input';
import { MatProgressBarModule } from '@angular/material/progress-bar';
import { MatSelectModule } from '@angular/material/select';
import { MatSort, MatSortModule } from '@angular/material/sort';
import { MatTabsModule } from '@angular/material/tabs';
import { MatTableDataSource, MatTableModule } from '@angular/material/table';
import { DecimalPipe } from '@angular/common';
import { MandiRate } from '../../models/mandi-rate.model';
import { MandiMarket, MandiRateService } from '../../services/mandi-rate.service';

@Component({
  selector: 'app-mandi-dashboard',
  imports: [
    DecimalPipe,
    MatButtonModule,
    MatFormFieldModule,
    MatIconModule,
    MatInputModule,
    MatProgressBarModule,
    MatSelectModule,
    MatSortModule,
    MatTabsModule,
    MatTableModule,
  ],
  templateUrl: './mandi-dashboard.component.html',
  styleUrl: './mandi-dashboard.component.scss',
})
export class MandiDashboardComponent implements AfterViewInit {
  private readonly mandiRateService = inject(MandiRateService);

  @ViewChild(MatSort) private sort?: MatSort;

  readonly rates = signal<MandiRate[]>([]);
  readonly activeMarket = signal<MandiMarket>('neemuch');
  readonly selectedMarketIndex = computed(() => this.activeMarket() === 'neemuch' ? 0 : 1);
  readonly searchTerm = signal('');
  readonly loading = this.mandiRateService.loading;
  readonly error = this.mandiRateService.error;
  readonly displayedColumns = [
    'commodity', 'estimatedArrivalBags', 'minPrice', 'maxPrice', 'modalPrice',
    'prevDayChangePct', 'buyingBand', 'recommendation',
  ];
  readonly dataSource = new MatTableDataSource<MandiRate>([]);

  readonly filteredRates = computed(() => {
    const query = this.searchTerm().trim().toLocaleLowerCase();

    if (!query) return this.rates();

    return this.rates().filter((rate) => Object.values(rate)
      .some((value) => String(value).toLocaleLowerCase().includes(query)));
  });

  readonly chartDate = computed(() => {
    const latest = this.rates().reduce((timestamp, rate) => Math.max(timestamp, Date.parse(rate.lastUpdated)), 0);
    return latest ? new Intl.DateTimeFormat('en-IN', {
      day: 'numeric',
      month: 'short',
      year: 'numeric',
      timeZone: 'Asia/Kolkata',
    }).format(latest) : '';
  });

  constructor() {
    effect(() => {
      this.dataSource.data = this.filteredRates();
    });
    this.loadRates();
  }

  ngAfterViewInit(): void {
    this.dataSource.sort = this.sort ?? null;
  }

  loadRates(): void {
    this.mandiRateService.getRates(this.activeMarket()).subscribe({
      next: (rates) => this.rates.set(rates),
      error: () => undefined,
    });
  }

  selectMarket(index: number): void {
    const market: MandiMarket = index === 1 ? 'mandsaur' : 'neemuch';
    if (market === this.activeMarket()) return;

    this.activeMarket.set(market);
    this.resetFilters();
    this.rates.set([]);
    this.loadRates();
  }

  resetFilters(): void {
    this.searchTerm.set('');
  }

  onSearch(event: Event): void {
    this.searchTerm.set((event.target as HTMLInputElement).value);
  }

  formatPrice(price: number): string {
    return new Intl.NumberFormat('en-IN', {
      style: 'currency',
      currency: 'INR',
      maximumFractionDigits: 0,
    }).format(price);
  }

  changeTone(change: number): string {
    if (change > 0) return 'positive';
    if (change < 0) return 'negative';
    return 'neutral';
  }
}