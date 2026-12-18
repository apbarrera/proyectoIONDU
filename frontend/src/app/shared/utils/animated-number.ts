import { DestroyRef, Signal, effect, inject, signal, untracked } from '@angular/core';

/**
 * Devuelve un número que sube (o baja) suavemente hasta el valor de `target` cada vez que este cambia.
 * Empieza en 0, así al cargar una pantalla las cifras "cuentan" hasta su valor.
 *
 * Sin animación (valor inmediato) si la persona pidió reducir el movimiento o si el navegador no puede
 * medirlo. Debe llamarse en un contexto de inyección (por ejemplo, en un campo del componente).
 */
export function animatedNumber(target: () => number, durationMs = 800): Signal<number> {
  const shown = signal(0);
  const destroyRef = inject(DestroyRef);
  let frame = 0;

  const stop = () => {
    if (frame) cancelAnimationFrame(frame);
    frame = 0;
  };
  const withoutMotion = () =>
    typeof matchMedia !== 'function' ||
    typeof requestAnimationFrame !== 'function' ||
    matchMedia('(prefers-reduced-motion: reduce)').matches;

  effect(() => {
    const to = target();
    untracked(() => {
      stop();
      const from = shown();
      if (from === to || withoutMotion()) {
        shown.set(to);
        return;
      }
      const start = performance.now();
      const step = (now: number) => {
        const progress = Math.min(1, (now - start) / durationMs);
        const eased = 1 - Math.pow(1 - progress, 3); // frena al final
        shown.set(progress === 1 ? to : from + (to - from) * eased);
        frame = progress < 1 ? requestAnimationFrame(step) : 0;
      };
      frame = requestAnimationFrame(step);
    });
  });

  destroyRef.onDestroy(stop);
  return shown.asReadonly();
}
