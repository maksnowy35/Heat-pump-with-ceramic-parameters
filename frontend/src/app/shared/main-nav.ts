import { Component, ElementRef, HostListener, inject, signal } from '@angular/core';
import { NavigationEnd, Router, RouterLink, RouterLinkActive } from '@angular/router';
import { filter } from 'rxjs';

interface Item {
  label: string;
  route: string;
}

export const MENU: { group: string; items: Item[] }[] = [
  { group: 'Data', items: [{ label: 'Record, flags and windows', route: '/record' }] },
  {
    group: 'Analysis',
    items: [
      { label: 'Whole record', route: '/overview' },
      { label: '30-minute window', route: '/window' },
      { label: 'One cycle', route: '/cycle' },
      { label: 'COP in blocks', route: '/cop' },
      { label: 'Uncertainty', route: '/uncertainty' },
      { label: 'Regenerator in the record', route: '/effectiveness' },
    ],
  },
  {
    group: 'Lab',
    items: [
      { label: 'NTC characteristic', route: '/ntc' },
      { label: 'Modbus RTU', route: '/modbus' },
      { label: 'Ceramic regenerator', route: '/regenerator' },
    ],
  },
  {
    group: 'Reference',
    items: [
      { label: 'Device and measurements', route: '/device' },
      { label: 'Model and sources', route: '/model' },
    ],
  },
];

/** Main navigation: one drop-down per group of tools. */
@Component({
  selector: 'app-main-nav',
  imports: [RouterLink, RouterLinkActive],
  template: `
    <nav aria-label="Main">
      @for (g of menu; track g.group) {
        <div class="group" [class.open]="open() === g.group" [class.here]="isHere(g.items)">
          <button type="button" [attr.aria-expanded]="open() === g.group" [attr.aria-controls]="'menu-' + g.group"
                  (click)="toggle(g.group)">{{ g.group }} <span aria-hidden="true">▾</span></button>
          @if (open() === g.group) {
            <ul [id]="'menu-' + g.group" class="menu">
              @for (i of g.items; track i.route) {
                <li><a [routerLink]="i.route" routerLinkActive="on">{{ i.label }}</a></li>
              }
            </ul>
          }
        </div>
      }
    </nav>
  `,
  styles: `
    nav { display: flex; gap: 0.4rem; flex-wrap: wrap; align-items: center; }
    .group { position: relative; }
    .group > button { border: 0; background: none; color: var(--steel); padding: 0.25rem 0.55rem; border-bottom: 2px solid transparent;
                      border-radius: 0; font-size: 1rem; }
    .group > button span { font-size: 0.7rem; margin-left: 0.15rem; }
    .group > button:hover, .group.open > button { color: var(--ink); }
    .group.here > button { color: var(--ink); border-bottom-color: var(--ink); }
    .menu { position: absolute; z-index: 20; top: calc(100% + 0.4rem); left: 0; min-width: 15rem; list-style: none; margin: 0;
            padding: 0.35rem 0; background: var(--panel); border: 1px solid var(--rule); border-radius: var(--radius);
            box-shadow: 0 6px 18px rgba(29, 42, 51, 0.12); }
    .menu a { display: block; padding: 0.35rem 0.9rem; color: var(--ink); text-decoration: none; font-size: 0.93rem; }
    .menu a:hover, .menu a:focus-visible { background: var(--paper); }
    .menu a.on { font-weight: 600; box-shadow: inset 3px 0 0 var(--ochre); }
  `,
})
export class MainNav {
  private router = inject(Router);
  private host = inject(ElementRef<HTMLElement>);
  readonly menu = MENU;
  open = signal<string | null>(null);
  private url = signal(this.router.url);

  constructor() {
    this.router.events.pipe(filter(e => e instanceof NavigationEnd)).subscribe(e => {
      this.url.set((e as NavigationEnd).urlAfterRedirects);
      this.open.set(null);
    });
  }

  toggle(g: string): void {
    this.open.set(this.open() === g ? null : g);
  }

  isHere(items: Item[]): boolean {
    const path = this.url().split(/[?#]/)[0];
    return items.some(i => path === i.route);
  }

  @HostListener('document:click', ['$event'])
  outside(e: MouseEvent): void {
    if (!this.host.nativeElement.contains(e.target as Node)) this.open.set(null);
  }

  @HostListener('document:keydown.escape')
  escape(): void {
    this.open.set(null);
  }
}
