import { signal } from '@angular/core';
import { TestBed } from '@angular/core/testing';
import { animatedNumber } from './animated-number';

type ConMedia = { matchMedia?: unknown };

describe('animatedNumber', () => {
  const ventana = window as unknown as ConMedia;

  beforeEach(() => vi.useFakeTimers());
  afterEach(() => {
    vi.useRealTimers();
    delete ventana.matchMedia;
  });

  function crear(objetivo: () => number) {
    return TestBed.runInInjectionContext(() => animatedNumber(objetivo, 800));
  }

  it('toma el valor de inmediato si el navegador no puede medir el movimiento', () => {
    delete ventana.matchMedia;
    const mostrado = crear(signal(120));
    TestBed.tick();
    expect(mostrado()).toBe(120);
  });

  it('toma el valor de inmediato si la persona pidió reducir el movimiento', () => {
    ventana.matchMedia = () => ({ matches: true });
    const mostrado = crear(signal(50));
    TestBed.tick();
    expect(mostrado()).toBe(50);
  });

  it('sube desde 0 hasta el valor y se detiene exactamente en él', () => {
    ventana.matchMedia = () => ({ matches: false });
    const mostrado = crear(signal(100));
    TestBed.tick();
    expect(mostrado()).toBe(0);

    vi.advanceTimersByTime(400); // a la mitad del tiempo
    expect(mostrado()).toBeGreaterThan(0);
    expect(mostrado()).toBeLessThan(100);

    vi.advanceTimersByTime(600); // ya terminó
    expect(mostrado()).toBe(100);
  });

  it('al cambiar el objetivo parte del valor que ya mostraba', () => {
    ventana.matchMedia = () => ({ matches: false });
    const objetivo = signal(100);
    const mostrado = crear(objetivo);
    TestBed.tick();
    vi.advanceTimersByTime(1000);
    expect(mostrado()).toBe(100);

    objetivo.set(40);
    TestBed.tick();
    vi.advanceTimersByTime(100);
    expect(mostrado()).toBeLessThan(100);
    expect(mostrado()).toBeGreaterThan(40);

    vi.advanceTimersByTime(900);
    expect(mostrado()).toBe(40);
  });
});
