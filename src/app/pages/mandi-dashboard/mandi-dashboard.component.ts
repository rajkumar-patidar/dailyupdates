import { AfterViewInit, Component, ViewChild, computed, effect, inject, signal } from '@angular/core';
import { MatButtonModule } from '@angular/material/button';
import { MatFormFieldModule } from '@angular/material/form-field';
import { MatIconModule } from '@angular/material/icon';
import { MatInputModule } from '@angular/material/input';
import { MatProgressBarModule } from '@angular/material/progress-bar';
import { MatSelectModule } from '@angular/material/select';
import { MatSort, MatSortModule } from '@angular/material/sort';
import { MatTableDataSource, MatTableModule } from '@angular/material/table';
import { DecimalPipe } from '@angular/common';
import { MandiRate, MandiRecommendation } from '../../models/mandi-rate.model';
import { MandiRateService } from '../../services/mandi-rate.service';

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
    MatTableModule,
  ],
  templateUrl: './mandi-dashboard.component.html',
  styleUrl: './mandi-dashboard.component.scss',
})
export class MandiDashboardComponent implements AfterViewInit {
  private readonly mandiRateService = inject(MandiRateService);

  @ViewChild(MatSort) private sort?: MatSort;

  readonly rates = signal<MandiRate[]>([]);
  readonly searchTerm = signal('');
  readonly recommendationFilter = signal<MandiRecommendation | 'ALL'>('ALL');
  readonly loading = this.mandiRateService.loading;
  readonly error = this.mandiRateService.error;
  readonly displayedColumns = [
    'commodity', 'minPrice', 'maxPrice', 'modalPrice', 'prevDayChangePct',
    'gradeNote', 'buyingBand', 'recommendation',
  ];
  readonly dataSource = new MatTableDataSource<MandiRate>([]);

  readonly filteredRates = computed(() => {
    const query = this.searchTerm().trim().toLocaleLowerCase();
    const recommendation = this.recommendationFilter();

    return this.rates().filter((rate) => {
      const matchesSearch = !query || `${rate.commodity} ${rate.gradeNote}`.toLocaleLowerCase().includes(query);
      const matchesRecommendation = recommendation === 'ALL' || rate.recommendation === recommendation;
      return matchesSearch && matchesRecommendation;
    });
  });

  readonly lastUpdated = computed(() => {
    const latest = this.rates().reduce((timestamp, rate) => Math.max(timestamp, Date.parse(rate.lastUpdated)), 0);
    return latest ? new Intl.DateTimeFormat('en-IN', { hour: '2-digit', minute: '2-digit' }).format(latest) : '';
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
    this.mandiRateService.getRates().subscribe({
      next: (rates) => this.rates.set(rates),
      error: () => undefined,
    });
  }

  resetFilters(): void {
    this.searchTerm.set('');
    this.recommendationFilter.set('ALL');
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