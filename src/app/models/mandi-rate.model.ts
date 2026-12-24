export type MandiRecommendation = 'STRONG BUY' | 'HOLD' | 'WATCH' | 'SELL';

export interface MandiRate {
  id: number;
  commodity: string;
  estimatedArrivalBags: number;
  minPrice: number;
  maxPrice: number;
  modalPrice: number;
  prevDayChangePct: number;
  gradeNote: string;
  buyingBand: string;
  recommendation: MandiRecommendation;
  lastUpdated: string;
}