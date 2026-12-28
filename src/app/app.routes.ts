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
		title: 'Research Assistant | Rajkumar Patidar',
	},
	{ path: 'about', component: AboutPage, title: 'Rajkumar Patidar | Developer & AI Builder' },
	{
		path: 'contact',
		loadComponent: () => import('./pages/contact/contact.page').then((module) => module.ContactPage),
		title: 'Contact | CodeWithRaj',
	},
	{
		path: 'mandi-dashboard',
		loadComponent: () => import('./pages/mandi-dashboard/mandi-dashboard.component').then((module) => module.MandiDashboardComponent),
		title: 'Mandi Rates | Daily Update',
	},
	{ path: '**', redirectTo: 'updates' },
];
