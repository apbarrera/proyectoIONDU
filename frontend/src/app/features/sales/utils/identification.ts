/**
 * Aviso temprano de una cédula o RUC mal escrito. Es la misma regla de app/sri/identificacion.py,
 * que es la que manda: en sociedades (9) y entidades públicas (6) no se exige el dígito
 * verificador porque el SRI ha emitido RUC que no lo cumplen.
 */
export function identificationError(value: string): string {
  if (!/^\d{10}(\d{3})?$/.test(value)) return 'Ingresa una cédula (10 dígitos) o un RUC (13 dígitos).';

  const province = Number(value.slice(0, 2));
  if (!((province >= 1 && province <= 24) || province === 30)) return 'Los dos primeros dígitos no son de una provincia.';

  const third = Number(value[2]);
  if (value.length === 13 && (third === 6 || third === 9)) return '';
  if (third > 5) return 'Revisa el número: el tercer dígito no es válido.';

  const sum = [...value.slice(0, 9)].reduce((total, digit, i) => {
    const product = Number(digit) * (i % 2 === 0 ? 2 : 1);
    return total + (product > 9 ? product - 9 : product);
  }, 0);
  if ((10 - (sum % 10)) % 10 !== Number(value[9])) return 'Revisa el número: el último dígito no coincide.';
  if (value.length === 13 && value.endsWith('000')) return 'El RUC no puede terminar en 000.';
  return '';
}
