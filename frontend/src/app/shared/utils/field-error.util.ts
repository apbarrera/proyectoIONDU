import { AbstractControl } from '@angular/forms';

/** Mensaje para un campo que ya se tocó y no es válido; `null` si no hay nada que avisar. */
export function fieldError(control: AbstractControl, patternMessage = 'Formato no válido.'): string | null {
  if (!control.touched || !control.invalid) return null;
  if (control.hasError('required')) return 'Este campo es obligatorio.';
  if (control.hasError('email')) return 'Correo no válido.';
  if (control.hasError('min')) return `El valor mínimo es ${control.getError('min').min}.`;
  if (control.hasError('pattern')) return patternMessage;
  return 'Valor no válido.';
}
