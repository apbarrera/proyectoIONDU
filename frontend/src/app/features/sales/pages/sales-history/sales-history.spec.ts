import { ComponentFixture, TestBed } from '@angular/core/testing';
import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';

import { SalesHistory, SaleRow, canVoid } from './sales-history';

const saleDto = (id: number, date: string) => ({
  id,
  number: id,
  date,
  customerId: null,
  customerName: 'CONSUMIDOR FINAL',
  customerIdentification: null,
  items: [{ productId: 12, productName: 'Café', quantity: 1, unitPrice: 4, subtotal: 4 }],
  subtotal: 4,
  ivaAmount: 0.6,
  total: 4.6,
  paymentMethod: 'tarjeta_credito',
  status: 'completada',
  observation: null,
  createdBy: 'Admin Demo',
  invoice: null,
});

describe('SalesHistory', () => {
  let component: SalesHistory;
  let fixture: ComponentFixture<SalesHistory>;
  let httpMock: HttpTestingController;

  beforeEach(async () => {
    await TestBed.configureTestingModule({
      imports: [SalesHistory],
      providers: [provideHttpClient(), provideHttpClientTesting()],
    }).compileComponents();

    httpMock = TestBed.inject(HttpTestingController);
    fixture = TestBed.createComponent(SalesHistory);
    component = fixture.componentInstance;
    await fixture.whenStable();

    flushPage([saleDto(2, '2026-11-22T10:00:00-05:00'), saleDto(1, '2026-11-21T10:00:00-05:00')]);
  });

  /** Responde la página pedida y sus contadores; devuelve los parámetros enviados. */
  function flushPage(items: object[], counts = { all: 2, authorized: 0, pending: 0, rejected: 0, none: 2 }) {
    httpMock.expectOne((r) => r.url === '/api/sales/counts').flush(counts);
    const req = httpMock.expectOne((r) => r.url === '/api/sales' && r.method === 'GET');
    req.flush({ items, total: items.length, page: 1, pageSize: 10 });
    return req.request.params;
  }

  it('carga las ventas desde el backend', () => {
    expect(component).toBeTruthy();
    expect(component.rows().map((row) => row.id)).toEqual([2, 1]);
    expect(component.rows()[0].folio).toBe('000002');
    expect(component.list.loading()).toBe(false);
  });

  it('muestra los contadores que calcula el servidor', () => {
    expect(component.counts()['none']).toBe(2);
    expect(component.counts()['all']).toBe(2);
  });

  it('emite la factura de una venta y la une a su fila', () => {
    component.issueInvoice(component.rows()[0]);

    const req = httpMock.expectOne('/api/sales/2/invoice');
    expect(req.request.method).toBe('POST');
    req.flush({
      id: 7,
      saleId: 2,
      invoiceNumber: '001-001-000000007',
      accessKey: '1'.repeat(49),
      authorizationStatus: 'autorizada',
      authorizationNumber: '1'.repeat(49),
      authorizationDate: '2026-11-22T10:01:00-05:00',
      messages: [],
      issueDate: '2026-11-22T10:00:30-05:00',
      subtotal: 4,
      taxes: 0.6,
      total: 4.6,
    });

    expect(component.rows()[0].invoice?.status).toBe('autorizada');
    expect(component.rows()[1].invoice).toBeUndefined();
    flushPage([]); // se vuelven a pedir los contadores
  });

  it('manda al servidor la pestaña y los filtros, desde la primera página', () => {
    component.list.page.set(3);
    component.criteria.set({ ...component.criteria(), client: ' Ana ', min: 4 });
    component.setFilter('authorized');

    const params = flushPage([]);
    expect(params.get('page')).toBe('1');
    expect(params.get('client')).toBe('Ana');
    expect(params.get('minTotal')).toBe('4');
    expect(params.get('invoiceStatus')).toBe('authorized');
    expect(params.has('product')).toBe(false);
  });

  it('solo permite anular ventas sin factura o con factura rechazada', () => {
    const base = component.rows()[0];
    const conEstado = (status: 'autorizada' | 'pendiente' | 'rechazada'): SaleRow => ({
      ...base,
      invoice: { ...({} as NonNullable<SaleRow['invoice']>), status },
    });

    expect(canVoid(base)).toBe(true);
    expect(canVoid(conEstado('rechazada'))).toBe(true);
    expect(canVoid(conEstado('autorizada'))).toBe(false);
    expect(canVoid(conEstado('pendiente'))).toBe(false);
    expect(canVoid({ ...base, status: 'anulada' })).toBe(false);
  });

  it('anula la venta con el motivo escrito', () => {
    component.voidReason.set('Cliente devolvió el producto');
    component.confirmVoid(component.rows()[1]);

    const req = httpMock.expectOne('/api/sales/1/void');
    expect(req.request.body).toEqual({ reason: 'Cliente devolvió el producto' });
    req.flush({ ...saleDto(1, '2026-11-21T10:00:00-05:00'), status: 'anulada' });
    flushPage([saleDto(2, '2026-11-22T10:00:00-05:00'), { ...saleDto(1, '2026-11-21T10:00:00-05:00'), status: 'anulada' }]);

    expect(component.rows()[1].status).toBe('anulada');
    expect(component.voiding()).toBe(false);
  });

  it('no envía la anulación sin un motivo', () => {
    component.voidReason.set(' ');
    component.confirmVoid(component.rows()[0]);
    httpMock.expectNone('/api/sales/2/void');
  });
});
