import { ComponentFixture, TestBed } from '@angular/core/testing';
import { Logo } from './logo';

describe('Logo', () => {
  let fixture: ComponentFixture<Logo>;

  beforeEach(async () => {
    await TestBed.configureTestingModule({ imports: [Logo] }).compileComponents();
    fixture = TestBed.createComponent(Logo);
    fixture.detectChanges();
  });

  it('dibuja por defecto el isotipo, en el azul de la marca', () => {
    const host: HTMLElement = fixture.nativeElement;
    const paths = host.querySelectorAll('path');
    expect(paths).toHaveLength(1);
    expect(paths[0].classList.contains('logo__accent')).toBe(true);
    expect(paths[0].getAttribute('d')).toMatch(/^M/);
  });

  it('dibuja el logotipo completo con letras y "O" por separado', () => {
    fixture.componentRef.setInput('variant', 'full');
    fixture.detectChanges();
    const host: HTMLElement = fixture.nativeElement;
    expect(host.querySelector('.logo__ink')).not.toBeNull();
    expect(host.querySelector('.logo__accent')).not.toBeNull();
  });

  it('el logotipo completo es más ancho que alto y el isotipo es cuadrado', () => {
    fixture.componentRef.setInput('size', 40);
    fixture.detectChanges();
    const host: HTMLElement = fixture.nativeElement;
    expect(host.style.getPropertyValue('--logo-width')).toBe('40px');

    fixture.componentRef.setInput('variant', 'full');
    fixture.detectChanges();
    expect(parseFloat(host.style.getPropertyValue('--logo-width'))).toBeGreaterThan(40 * 4);
  });

  it('se expone como imagen con el nombre de la marca', () => {
    const host: HTMLElement = fixture.nativeElement;
    expect(host.getAttribute('role')).toBe('img');
    expect(host.getAttribute('aria-label')).toBe('IONDU');
  });
});
