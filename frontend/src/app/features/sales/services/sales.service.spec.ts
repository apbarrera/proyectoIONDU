import { TestBed } from '@angular/core/testing';
import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';

import { SalesService } from './sales.service';
import { Sale } from '../models/sale.model';

describe('SalesService', () => {
  let service: SalesService;
  let httpMock: HttpTestingController;

  const dto = (id: number) => ({
    id,
    number: id - 2, // distinto del id: el folio sale del número por empresa
    date: '2026-11-22T10:00:00-05:00',
    customerId: 5,
    customerName: 'Juan Pérez',
    customerIdentification: '1710000009',
    items: [
      { productId: 12, productName: 'Café', quantity: 2, unitPrice: 4.5, subtotal: 9 },
      { productId: null, productName: 'Instalación', quantity: 1, unitPrice: 15, subtotal: 15 },
    ],
    subtotal: 24,
    ivaAmount: 3.6,
    total: 27.6,
    paymentMethod: 'efectivo',
    status: 'completada',
    observation: 'Entrega',
    createdBy: 'Admin Demo',
    invoice: null as unknown,
  });

  beforeEach(() => {
    TestBed.configureTestingModule({ providers: [provideHttpClient(), provideHttpClientTesting()] });
    service = TestBed.inject(SalesService);
    httpMock = TestBed.inject(HttpTestingController);
  });

  afterEach(() => httpMock.verify());

  /** Pide la primera página, responde con `items` y devuelve las ventas ya convertidas. */
  const listar = (...items: unknown[]) => {
    let result: Sale[] = [];
    service.listSales(1, '', {}).subscribe((page) => (result = page.items));
    httpMock.expectOne((r) => r.url === '/api/sales').flush({ items, total: items.length, page: 1, pageSize: 10 });
    return result;
  };

  it('pide una sola página y no envía los filtros vacíos', () => {
    service.listSales(2, 'ana', { from: '', client: 'Ana', minTotal: null }).subscribe();

    const req = httpMock.expectOne((r) => r.url === '/api/sales');
    expect(req.request.params.keys().sort()).toEqual(['client', 'page', 'pageSize', 'search']);
    req.flush({ items: [], total: 0, page: 2, pageSize: 10 });
  });

  it('convierte las líneas de concepto libre (sin producto) a productId vacío', () => {
    expect(listar(dto(1))[0].items.map((i) => i.productId)).toEqual([12, 0]);
  });

  it('createSale envía el cuerpo del contrato', () => {
    service
      .createSale({
        customerId: 5,
        items: [{ productId: 12, quantity: 2 }],
        paymentMethod: 'efectivo',
        observation: ' Entrega ',
      })
      .subscribe((sale) => expect(sale.folio).toBe('000007'));

    const req = httpMock.expectOne('/api/sales');
    expect(req.request.body).toEqual({
      customerId: 5,
      items: [{ productId: 12, quantity: 2, discount: 0 }],
      paymentMethod: 'efectivo',
      observation: 'Entrega',
    });
    req.flush(dto(9));
  });

  it('trae quién registró la venta y el estado de su factura', () => {
    const conFactura = {
      ...dto(3),
      invoice: {
        id: 4,
        saleId: 3,
        invoiceNumber: '001-001-000000004',
        accessKey: null,
        authorizationStatus: 'rechazada',
        authorizationNumber: null,
        authorizationDate: null,
        messages: [{ identifier: '43', message: 'Clave registrada', additionalInformation: null, type: 'ERROR' }],
        issueDate: '2026-11-22T10:00:30-05:00',
        subtotal: 24,
        taxes: 3.6,
        total: 27.6,
      },
    };
    const [facturada, sinFactura] = listar(conFactura, dto(1));
    expect(facturada.createdBy).toBe('Admin Demo');
    expect(facturada.invoice?.status).toBe('rechazada');
    expect(facturada.invoice?.rejectionReason).toBe('Clave registrada');
    expect(sinFactura.invoice).toBeUndefined();
  });

  it('voidSale envía el motivo y reemplaza la venta anulada', () => {
    let voided: Sale | undefined;
    service.voidSale(1, '  Error de cobro ').subscribe((sale) => (voided = sale));
    const req = httpMock.expectOne('/api/sales/1/void');
    expect(req.request.method).toBe('POST');
    expect(req.request.body).toEqual({ reason: 'Error de cobro' });
    req.flush({ ...dto(1), status: 'anulada' });

    expect(voided?.status).toBe('anulada');
  });
});
