import { TestBed } from '@angular/core/testing';
import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { provideRouter } from '@angular/router';

import { EmailDrafts } from './email-drafts';

const DRAFT = {
  id: 7,
  receivedAt: '2026-12-01T10:00:00-05:00',
  fromAddress: 'ventas@proveedor.example',
  subject: 'Factura',
  supplierRuc: '1790012345001',
  supplierName: 'Proveedor',
  receiptNumber: '001-001-000000123',
  issueDate: '2026-12-01',
  subtotal: 10,
  ivaAmount: 1.5,
  total: 11.5,
  lines: [],
  status: 'pendiente' as const,
  expenseId: null,
};

describe('EmailDrafts', () => {
  let http: HttpTestingController;

  async function create() {
    const fixture = TestBed.createComponent(EmailDrafts);
    http.expectOne('/api/expense-drafts').flush([DRAFT]);
    http.expectOne('/api/expense-categories').flush([{ id: 3, name: 'Insumos', description: null, predefined: true }]);
    await fixture.whenStable();
    return fixture.componentInstance;
  }

  beforeEach(async () => {
    await TestBed.configureTestingModule({
      imports: [EmailDrafts],
      providers: [provideHttpClient(), provideHttpClientTesting(), provideRouter([])],
    }).compileComponents();
    http = TestBed.inject(HttpTestingController);
  });

  afterEach(() => http.verify());

  it('no confirma sin elegir la categoría', async () => {
    const component = await create();

    component.open(DRAFT);
    component.confirm();

    http.expectNone('/api/expense-drafts/7/confirm');
  });

  it('confirma el borrador y lo quita de la lista', async () => {
    const component = await create();

    component.open(DRAFT);
    component.form.patchValue({ categoryId: 3 });
    component.confirm();

    const request = http.expectOne('/api/expense-drafts/7/confirm');
    expect(request.request.body).toEqual({ categoryId: 3, total: 11.5, paymentMethod: 'transferencia' });
    request.flush({});

    expect(component.drafts()).toEqual([]);
    expect(component.reviewing()).toBeNull();
  });
});
