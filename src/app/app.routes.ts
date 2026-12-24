import { Routes } from '@angular/router';
import { AboutPage } from './pages/about/about.page';

export const routes: Routes = [
	{
		path: '',
		loadComponent: () => import('./pages/home/home.page').then((module) => module.HomePage),
		title: 'Daily Updates | Daily Update',
	},
	{
		path: 'updates',
		loadComponent: () => import('./pages/home/home.page').then((module) => module.HomePage),
		title: 'Daily Updates | Daily Update',
	},
	{
		path: 'chat',
		loadComponent: () => import('./pages/chat/chat.page').then((module) => module.ChatPage),
		title: 'Kisan Mitra AI | Daily Update',
	},
	{ path: 'about', component: AboutPage, title: 'About | Daily Update' },
	{
		path: 'mandi-dashboard',
		loadComponent: () => import('./pages/mandi-dashboard/mandi-dashboard.component').then((module) => module.MandiDashboardComponent),
		title: 'Mandi Rates | Daily Update',
	},
	{ path: '**', redirectTo: 'updates' },
];
