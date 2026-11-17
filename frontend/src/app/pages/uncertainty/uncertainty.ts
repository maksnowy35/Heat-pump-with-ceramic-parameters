import { Component, computed, inject, signal } from '@angular/core';
import { toObservable, toSignal } from '@angular/core/rxjs-interop';
import { catchError, debounceTime, map, of, startWith, switchMap } from 'rxjs';

import { Api } from '../../core/api';
import { Datasets } from '../../core/datasets';
import { errorMessage, eventValue, fix, num, pct } from '../../core/format';
import { Mode } from '../../core/mode';
import { InstrumentLimits, PAPER_INSTRUMENTS, UncertaintyResponse } from '../../core/models';
import { COP_TOTAL_COLOR, OCHRE, SIGNAL } from '../../core/palette';
import { Selection } from '../../core/selection';
import { ChartView, Series } from '../../shared/chart';
import { DatasetBar } from '../../shared/dataset-bar';
import { ToolHead } from '../../shared/tool-head';
import { WindowPicker } from '../../shared/window-picker';

type Result = { state: 'loading' } | { state: 'ok'; data: UncertaintyResponse } | { state: 'error'; message: string };

@Component({
  selector: 'app-uncertainty',
  imports: [ChartView, DatasetBar, ToolHead, WindowPicker],
  templateUrl: './uncertainty.html',
  styleUrl: './uncertainty.scss',
})
export class UncertaintyPage {
  private api = inject(Api);
  readonly ds = inject(Datasets);
  readonly sel = inject(Selection);
  readonly calc = inject(Mode);
  readonly fix = fix;
  readonly num = num;
  readonly pct = pct;
  readonly value = eventValue;

  limits = signal<InstrumentLimits>({ ...PAPER_INSTRUMENTS });

  private request = computed(() => ({
    id: this.ds.selectedId(), start: this.sel.start(), minutes: this.sel.minutes(), cop: this.calc.cop(), ins: this.limits(),
  }));

  result = toSignal(
    toObservable(this.request).pipe(
      debounceTime(200),
      switchMap(r =>
        this.api.uncertainty(r.id, r.start, r.minutes, r.cop, r.ins).pipe(
          map(data => ({ state: 'ok', data }) as Result),
          catchError(err => of({ state: 'error', message: errorMessage(err) } as Result)),
          startWith({ state: 'loading' } as Result),
        ),
      ),
    ),
    { initialValue: { state: 'loading' } as Result },
  );
  private last: UncertaintyResponse | null = null;
  data = computed(() => {
    const r = this.result();
    if (r.state === 'ok') this.last = r.data;
    return r.state === 'ok' ? r.data : r.state === 'loading' ? this.last : null;
  });
  error = computed(() => {
    const r = this.result();
    return r.state === 'error' ? r.message : null;
  });

  isPaper = computed(() => JSON.stringify(this.limits()) === JSON.stringify(PAPER_INSTRUMENTS));

  histogram = computed<Series[]>(() => {
    const d = this.data();
    if (!d) return [];
    const { edges, counts, n } = d.monte_carlo;
    const x: number[] = [];
    const y: (number | null)[] = [];
    counts.forEach((c, i) => {
      x.push(edges[i], edges[i], edges[i + 1], edges[i + 1]);
      y.push(0, c / n, c / n, 0);
    });
    return [{ label: 'Monte Carlo', x, y, color: COP_TOTAL_COLOR, width: 1.5 }];
  });

  markers = computed(() => {
    const d = this.data();
    if (!d) return [];
    const u = 2 * d.u_rel * d.cop;
    return [
      { x: d.cop - u, label: 'GUM −U', color: SIGNAL },
      { x: d.cop + u, label: 'GUM +U', color: SIGNAL },
      { x: d.monte_carlo.low, label: 'MC 2.5 %', color: OCHRE, row: 1 },
      { x: d.monte_carlo.high, label: 'MC 97.5 %', color: OCHRE, row: 1 },
    ];
  });

  set(key: keyof InstrumentLimits, e: Event, scale = 1): void {
    const v = eventValue(e);
    if (isFinite(v) && v >= 0) this.limits.update(l => ({ ...l, [key]: v / scale }));
  }

  reset(): void {
    this.limits.set({ ...PAPER_INSTRUMENTS });
  }
}
