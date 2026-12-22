export type UpdateStatus = 'shared' | 'in-progress' | 'complete';

export interface DailyUpdate {
  category: string;
  title: string;
  summary: string;
  author: string;
  publishedAt: string;
  icon: string;
  status: UpdateStatus;
}