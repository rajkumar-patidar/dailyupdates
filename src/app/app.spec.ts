import { TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';
import { App } from './app';
import { routes } from './app.routes';

describe('App', () => {
  beforeEach(async () => {
    await TestBed.configureTestingModule({
      imports: [App],
      providers: [provideRouter(routes)],
    })
      .compileComponents();
  });

  it('should create the app', () => {
    const fixture = TestBed.createComponent(App);
    const app = fixture.componentInstance;
    expect(app).toBeTruthy();
  });

  it('should render the primary navigation links', async () => {
    const fixture = TestBed.createComponent(App);
    fixture.detectChanges();
    await fixture.whenStable();
    const compiled = fixture.nativeElement as HTMLElement;
    const navigation = compiled.querySelector('nav');
    expect(navigation?.textContent).toContain('Mandi Rates');
    expect(navigation?.textContent).toContain('Updates');
    expect(navigation?.textContent).toContain('Chat');
    expect(navigation?.textContent).toContain('About');
    expect(navigation?.textContent).toContain('Contact');
    expect(compiled.querySelector('.theme-toggle')).toBeTruthy();

    (compiled.querySelector('.theme-toggle') as HTMLButtonElement).click();
    fixture.detectChanges();
    expect(compiled.querySelector('.site-shell')?.classList.contains('dark-theme')).toBe(true);
  });
});
