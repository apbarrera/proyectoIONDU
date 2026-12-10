import { signal } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { Observable, Subject, catchError, of, switchMap, timer } from 'rxjs';

import { PageRequest } from '../models/pagination.model';

export const PAGE_SIZE = 10;

/**
 * Lista que el servidor pagina y filtra: solo se descarga la página que se ve.
 * Debe crearse en un contexto de inyección (como campo de un componente).
 */
export function pagedList<T>(fetch: (page: number, search: string) => Observable<{ items: T[]; total: number }>) {
  const rows = signal<T[]>([]);
  const total = signal(0);
  const page = signal(1);
  const loading = signal(true);
  const search = signal('');
  const trigger = new Subject<number>();

  trigger
    .pipe(
      // Una petición nueva cancela la anterior: nunca se pinta una respuesta atrasada.
      switchMap((delay) => {
        const request = () =>
          // El interceptor ya mostró el error.
          fetch(page(), search()).pipe(catchError(() => of(null)));
        return delay ? timer(delay).pipe(switchMap(request)) : request();
      }),
      takeUntilDestroyed(),
    )
    .subscribe((result) => {
      loading.set(false);
      if (!result) return;
      rows.set(result.items);
      total.set(result.total);
    });

  const load = (delay = 0): void => {
    loading.set(true);
    trigger.next(delay);
  };

  load();

  return {
    rows,
    total,
    page,
    loading,
    search,
    /** Vuelve a pedir la página actual (después de crear o cambiar algo). */
    reload: () => load(),
    /** Vuelve a la primera página (después de cambiar un filtro). */
    reset: (delay = 0) => {
      page.set(1);
      load(delay);
    },
    /** Lo que pide la tabla: otra página u otra búsqueda. */
    go: (request: PageRequest) => {
      const term = request.search ?? '';
      const searching = term !== search();
      search.set(term);
      page.set(searching ? 1 : request.page);
      load(searching ? 300 : 0);
    },
  };
}
