import { Component, computed, input } from '@angular/core';
import {
  LOGO_FULL_ACCENT_PATH,
  LOGO_FULL_INK_PATH,
  LOGO_FULL_RATIO,
  LOGO_FULL_VIEWBOX,
  LOGO_MARK_PATH,
  LOGO_MARK_VIEWBOX,
} from './logo-mark.const';

/**
 * Logo de IONDU como SVG en línea, según el manual de marca.
 * - `mark`: el isotipo (anillo con corte diagonal), siempre en Vivo Índigo.
 * - `full`: el logotipo con la palabra completa. Las letras usan `currentColor`, así que pasan solas
 *   de azul marino (tema claro) a gris luminoso (tema oscuro, barra lateral); la "O" va en azul de marca.
 * `size` es el alto en píxeles.
 */
@Component({
  selector: 'app-logo',
  templateUrl: './logo.html',
  styleUrl: './logo.scss',
  host: {
    '[style.--logo-height.px]': 'size()',
    '[style.--logo-width.px]': 'width()',
    role: 'img',
    'aria-label': 'IONDU',
  },
})
export class Logo {
  size = input(32);
  variant = input<'mark' | 'full'>('mark');

  readonly width = computed(() => (this.variant() === 'full' ? this.size() * LOGO_FULL_RATIO : this.size()));

  readonly markViewBox = LOGO_MARK_VIEWBOX;
  readonly markPath = LOGO_MARK_PATH;
  readonly fullViewBox = LOGO_FULL_VIEWBOX;
  readonly inkPath = LOGO_FULL_INK_PATH;
  readonly accentPath = LOGO_FULL_ACCENT_PATH;
}
