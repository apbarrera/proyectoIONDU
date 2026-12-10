/** Rango inclusivo de fechas `AAAA-MM-DD`, tomando el día en Ecuador. Un extremo vacío no limita. */
export function inDateRange(iso: string, from: string, to: string): boolean {
  const day = new Date(iso).toLocaleDateString('en-CA', { timeZone: 'America/Guayaquil' });
  return (!from || day >= from) && (!to || day <= to);
}

/** Rango inclusivo de montos. `null` no limita. */
export function inAmountRange(value: number, min: number | null, max: number | null): boolean {
  return (min === null || value >= min) && (max === null || value <= max);
}

/** Valores distintos y ordenados para las opciones de un filtro. */
export function distinctOptions(values: string[]): string[] {
  return [...new Set(values.filter(Boolean))].sort((a, b) => a.localeCompare(b, 'es'));
}
