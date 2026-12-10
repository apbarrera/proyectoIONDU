import { Component, inject, signal } from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';
import { NavigationEnd, Router, RouterOutlet } from '@angular/router';
import { filter, map } from 'rxjs';
import { Header } from '../header/header';
import { Sidebar } from '../sidebar/sidebar';
import { FloatingAiPanel } from '../../../features/ai-agent/components/floating-ai-panel/floating-ai-panel';

@Component({
  selector: 'app-shell',
  imports: [RouterOutlet, Header, Sidebar, FloatingAiPanel],
  templateUrl: './shell.html',
  styleUrl: './shell.scss',
})
export class Shell {
  private readonly router = inject(Router);

  mobileNavOpen = signal(false);

  /** En la página del agente el panel flotante sobra y en el celular tapaba el micrófono. */
  readonly onAiPage = toSignal(
    this.router.events.pipe(
      filter((event) => event instanceof NavigationEnd),
      map((event) => event.urlAfterRedirects.startsWith('/ai')),
    ),
    { initialValue: this.router.url.startsWith('/ai') },
  );

  toggleMobileNav(): void {
    this.mobileNavOpen.update((v) => !v);
  }

  closeMobileNav(): void {
    this.mobileNavOpen.set(false);
  }
}
