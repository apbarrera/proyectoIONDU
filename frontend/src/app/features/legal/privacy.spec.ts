import { signal } from '@angular/core';
import { TestBed } from '@angular/core/testing';
import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { provideRouter } from '@angular/router';

import { AuthService, AuthStatus } from '../../core/services/auth.service';
import { Privacy } from './privacy';

async function render(status: AuthStatus) {
  await TestBed.configureTestingModule({
    imports: [Privacy],
    providers: [
      provideRouter([]),
      provideHttpClient(),
      provideHttpClientTesting(),
      { provide: AuthService, useValue: { status: signal(status) } },
    ],
  }).compileComponents();
  const fixture = TestBed.createComponent(Privacy);
  fixture.detectChanges();
  return { fixture, http: TestBed.inject(HttpTestingController) };
}

describe('Privacy', () => {
  it('sin sesión no pide datos ni inventa un responsable', async () => {
    const { fixture, http } = await render('unauthenticated');

    http.expectNone('/api/company');
    expect(fixture.nativeElement.textContent).toContain('la empresa que te dio acceso');
    expect(fixture.nativeElement.textContent).toContain('Borrador');
  });

  it('con sesión muestra como responsable a la empresa activa', async () => {
    const { fixture, http } = await render('authenticated');

    http.expectOne('/api/company').flush({
      businessName: 'Empresa de Prueba',
      ruc: '1790000000001',
      email: 'datos@prueba.test',
      address: null,
    });
    await fixture.whenStable();
    fixture.detectChanges();

    const text = fixture.nativeElement.textContent;
    expect(text).toContain('Empresa de Prueba');
    expect(text).toContain('1790000000001');
    expect(text).toContain('datos@prueba.test');
  });
});
