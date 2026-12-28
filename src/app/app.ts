import { Component, signal } from '@angular/core';
import { MatButtonModule } from '@angular/material/button';
import { MatIconModule } from '@angular/material/icon';
import { RouterLink, RouterLinkActive, RouterOutlet } from '@angular/router';

@Component({
  imports: [MatButtonModule, MatIconModule, RouterLink, RouterLinkActive, RouterOutlet],
  selector: 'app-root',
  styleUrl: './app.scss',
  templateUrl: './app-shell.html',
})
export class App {
  readonly darkTheme = signal(typeof localStorage !== 'undefined' && localStorage.getItem('codewithraj-theme') === 'dark');

  toggleTheme(): void {
    this.darkTheme.update((enabled) => !enabled);
    if (typeof localStorage !== 'undefined') {
      localStorage.setItem('codewithraj-theme', this.darkTheme() ? 'dark' : 'light');
    }
  }
}
