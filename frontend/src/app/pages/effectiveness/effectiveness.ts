import { Component, computed, inject, signal } from '@angular/core';
import { toObservable, toSignal } from '@angular/core/rxjs-interop';
import { catchError, map, of, startWith, switchMap } from 'rxjs';

import { Api } from '../../core/api';
import { Datasets } from '../../core/datasets';
import { errorMessage, eventText, fix, pct, stamp } from '../../core/format';
import { EffectivenessResponse } from '../../core/models';
import { FROST, LEAF, STEEL, withAlpha } from '../../core/palette';
import { ChartView, Series } from '../../shared/chart';
import { DatasetBar } from '../../shared/dataset-bar';
import { ToolHead } from '../../shared/tool-head';

type Result = { state: 'loading' } | { state: 'ok'; data: EffectivenessResponse } | { state: 'error'; message: string };

@Component({
  selector: 'app-effectiveness',
  imports: [ChartView, DatasetBar, ToolHead],
  templateUrl: './effectiveness.html',
})
export class EffectivenessPage {
  private api = inject(Api);
  readonly ds = inject(Datasets);
  readonly fix = fix;
  readonly pct = pct;
  readonly stamp = stamp;
  readonly points = ['t1', 't2', 't3', 't4', 't5'];

  theta21 = signal('t3');
  theta22 = signal('t2');
  theta11 = signal('t1');
  showOn = signal(false);

  private request = computed(() => ({
    id: this.ds.selectedId(), key: this.ds.selected()?.missing_flags,
    body: { theta21: this.theta21(), theta22: this.theta22(), theta11: this.theta11(), m_ratio: 1 },
  }));

  result = toSignal(
    toObservable(this.request).pipe(
      switchMap(r =>
        this.api.effectiveness(r.id, r.body).pipe(
          map(data => ({ state: 'ok', data }) as Result),
          catchError(err => of({ state: 'error', message: errorMessage(err) } as Result)),
          startWith({ state: 'loading' } as Result),
        ),
      ),
    ),
    { initialValue: { state: 'loading' } as Result },
  );
  data = computed(() => {
    const r = this.result();
    return r.state === 'ok' ? r.data : null;
  });
  error = computed(() => {
    const r = this.result();
    return r.state === 'error' ? r.message : null;
  });

  bands = computed(() =>
    (this.data()?.periods ?? []).map(p => {
      const o = new Date(this.data()!.origin.slice(0, 19) + 'Z').getTime();
      const h = (iso: string) => (new Date(iso.slice(0, 19) + 'Z').getTime() - o) / 3.6e6;
      return { from: h(p.start), to: h(p.end), color: withAlpha(LEAF, 0.1), label: 'compressor off' };
    }),
  );

  series = computed<Series[]>(() => {
    const d = this.data();
    if (!d) return [];
    const pick = (on: boolean, y: (number | null)[]) => ({
      x: d.hours.filter((_, i) => d.compressor[i] === on) as number[],
      y: y.filter((_, i) => d.compressor[i] === on),
    });
    const out: Series[] = [
      { label: 'η temperature, compressor off', color: LEAF, points: 2.5, line: false, ...pick(false, d.eta_t) },
      { label: 'η moisture, compressor off', color: FROST, points: 2, line: false, ...pick(false, d.eta_x) },
    ];
    if (this.showOn()) {
      out.push({ label: 'apparent η, compressor on', color: STEEL, points: 1.2, line: false, ...pick(true, d.eta_t) });
    }
    return out;
  });

  lastHour = computed(() => {
    const h = this.data()?.hours ?? [];
    return Math.ceil((h[h.length - 1] ?? 0) as number);
  });

  setPoint(which: 'theta21' | 'theta22' | 'theta11', e: Event): void {
    this[which].set(eventText(e));
  }
}
