import { TestBed } from '@angular/core/testing';
import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';

import { EmailInboxSettings } from './email';

const URL = '/api/company/email-inbox';
const SAVED = {
  server: 'imap.example.com',
  port: 993,
  security: 'ssl',
  username: 'facturas@example.com',
  folder: 'INBOX',
  enabled: true,
  lastReadAt: null,
  lastError: null,
};

describe('EmailInboxSettings', () => {
  let http: HttpTestingController;

  function create() {
    const fixture = TestBed.createComponent(EmailInboxSettings);
    return fixture.componentInstance;
  }

  beforeEach(async () => {
    await TestBed.configureTestingModule({
      imports: [EmailInboxSettings],
      providers: [provideHttpClient(), provideHttpClientTesting()],
    }).compileComponents();
    http = TestBed.inject(HttpTestingController);
  });

  afterEach(() => http.verify());

  it('sin cuenta guardada exige la clave', () => {
    const component = create();
    http.expectOne(URL).flush({}, { status: 404, statusText: 'Not Found' });

    component.form.patchValue({ server: 'imap.example.com', username: 'facturas@example.com' });
    component.save();

    expect(component.inbox()).toBeNull();
    http.expectNone(URL);
  });

  it('al editar sin escribir la clave no la envía', () => {
    const component = create();
    http.expectOne(URL).flush(SAVED);

    component.save();

    const request = http.expectOne(URL);
    expect(request.request.method).toBe('PUT');
    expect('password' in request.request.body).toBe(false);
    request.flush(SAVED);
  });
});
