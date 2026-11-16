import { Component, computed, inject, input, signal } from '@angular/core';

import { Api } from '../core/api';
import { Datasets } from '../core/datasets';
import { errorMessage } from '../core/format';
import { Mode } from '../core/mode';
import { Selection } from '../core/selection';
import { ToolHead } from './tool-head';

const KIND_LABELS: Record<string, string> = { window: 'window', blocks: 'COP blocks', cycle: 'cycle', record: 'whole record' };

/** Download the figures of the current view (ZIP) or the COP results (Excel). */
@Component({
  selector: 'app-export-panel',
  imports: [ToolHead],
  template: `
    <section class="section export">
      <app-tool-head id="export" [level]="2" />
      <div class="row">
        <div class="chips" role="group" aria-label="Figures">
          @for (k of allKinds; track k) {
            <button type="button" class="chip" [class.on]="chosen().includes(k)" [attr.aria-pressed]="chosen().includes(k)"
                    (click)="toggle(k)">{{ labels[k] }}</button>
          }
        </div>
        <div class="segmented" role="group" aria-label="Format">
          @for (f of formats; track f) {
            <button type="button" [class.on]="format() === f" (click)="format.set(f)">{{ f.toUpperCase() }}</button>
          }
        </div>
        <div class="segmented" role="group" aria-label="Language of the labels">
          <button type="button" [class.on]="lang() === 'pl'" (click)="lang.set('pl')">PL</button>
          <button type="button" [class.on]="lang() === 'en'" (click)="lang.set('en')">EN</button>
        </div>
        <button type="button" class="primary" [disabled]="busy() || !chosen().length" (click)="download('figures')">
          {{ busy() === 'figures' ? 'Drawing…' : 'Figures (.zip)' }}
        </button>
        <button type="button" [disabled]="!!busy()" (click)="download('xlsx')">{{ busy() === 'xlsx' ? 'Writing…' : 'Excel (.xlsx)' }}</button>
      </div>
      @if (error(); as e) { <p class="error">{{ e }}</p> }
    </section>
  `,
  styles: `
    .row { display: flex; flex-wrap: wrap; align-items: center; gap: 0.7rem 1rem; }
    .row .segmented { margin: 0; }
    .chip { font-size: 0.85rem; }
  `,
})
export class ExportPanel {
  private api = inject(Api);
  private ds = inject(Datasets);
  private sel = inject(Selection);
  private calc = inject(Mode);

  kinds = input<string[]>(['window', 'blocks', 'cycle']);
  /** start of the exported window; defaults to the shared selection */
  start = input<string | null>(null);
  minutes = input<number | null>(null);

  readonly allKinds = ['window', 'blocks', 'cycle', 'record'];
  readonly labels = KIND_LABELS;
  readonly formats: ('svg' | 'png' | 'pdf')[] = ['svg', 'png', 'pdf'];

  private picked = signal<string[] | null>(null);
  chosen = computed(() => this.picked() ?? this.kinds());
  format = signal<'svg' | 'png' | 'pdf'>('svg');
  lang = signal<'pl' | 'en'>('pl');
  busy = signal<'figures' | 'xlsx' | null>(null);
  error = signal<string | null>(null);

  toggle(k: string): void {
    const now = this.chosen();
    this.picked.set(now.includes(k) ? now.filter(x => x !== k) : [...now, k]);
  }

  download(kind: 'figures' | 'xlsx'): void {
    const start = (this.start() ?? this.sel.start()).slice(0, 19);
    const body = {
      start,
      minutes: this.minutes() ?? this.sel.minutes(),
      kinds: this.chosen(),
      format: this.format(),
      lang: this.lang(),
      cop: this.calc.cop(),
    };
    this.busy.set(kind);
    this.error.set(null);
    this.api.exportFile(this.ds.selectedId(), kind, body).subscribe({
      next: blob => {
        const stamp = start.replace(/[-:]/g, '').replace('T', '_');
        const url = URL.createObjectURL(blob);
        const a = document.createElement('a');
        a.href = url;
        a.download = kind === 'xlsx' ? `cop_${stamp}.xlsx` : `figures_${stamp}_${this.lang()}.zip`;
        a.click();
        URL.revokeObjectURL(url);
        this.busy.set(null);
      },
      error: err => {
        this.busy.set(null);
        this.error.set(err.status === 422 ? 'The window is not in the selected record.' : errorMessage(err));
      },
    });
  }
}
