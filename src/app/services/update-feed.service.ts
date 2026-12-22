import { Injectable, signal } from '@angular/core';
import { DailyUpdate } from '../models/daily-update.model';

@Injectable({ providedIn: 'root' })
export class UpdateFeedService {
  readonly updates = signal<DailyUpdate[]>([
    {
      category: 'Product',
      title: 'The new onboarding flow is ready for a first look',
      summary: 'The shorter welcome path is in review. I have added the handoff notes for the support team.',
      author: 'Maya Chen',
      publishedAt: '12 min ago',
      icon: 'auto_awesome',
      status: 'shared',
    },
    {
      category: 'Research',
      title: 'Customer interviews surfaced a useful pattern',
      summary: 'People want one place to catch up without digging through a long thread. Notes are ready to share.',
      author: 'Andre Lewis',
      publishedAt: '48 min ago',
      icon: 'forum',
      status: 'complete',
    },
    {
      category: 'Design',
      title: 'Polishing the handoff details this afternoon',
      summary: 'Spacing and empty states are being checked across the mobile layouts before the final pass.',
      author: 'Inez Patel',
      publishedAt: '2 hours ago',
      icon: 'draw',
      status: 'in-progress',
    },
  ]);
}