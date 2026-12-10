import { afterEach, describe, expect, it, vi } from 'vitest';

import { todayInEcuador } from './date-range.util';

describe('todayInEcuador', () => {
  afterEach(() => vi.useRealTimers());

  it('no adelanta el día después de las 19:00 de Ecuador', () => {
    vi.useFakeTimers();
    vi.setSystemTime(new Date('2026-12-09T20:00:00-05:00')); // en UTC ya es 10 de diciembre

    expect(todayInEcuador()).toBe('2026-12-09');
  });
});
