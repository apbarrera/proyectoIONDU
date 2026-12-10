import { Injectable, inject } from '@angular/core';
import { HttpClient, HttpParams } from '@angular/common/http';
import { Observable, map } from 'rxjs';

import { environment } from '../../../../environments/environment';
import { PaymentMethod, Sale, SaleLineItem, SaleStatus } from '../models/sale.model';
import { InvoiceDto, invoiceFromDto } from '../../billing/models/invoice.mapper';
import { PAGE_SIZE } from '../../../core/utils/paged-list';

interface SaleItemDto {
  productId: number | null;
  productName: string;
  quantity: number;
  unitPrice: number;
  subtotal: number;
  discount?: number;
  vatPercentageCode?: string;
}

interface SaleDto {
  id: number;
  number: number;
  date: string;
  customerId: number | null;
  customerName: string;
  customerIdentification: string | null;
  items: SaleItemDto[];
  subtotal: number;
  ivaAmount: number;
  total: number;
  paymentMethod: PaymentMethod;
  status: SaleStatus;
  observation: string | null;
  createdBy: string | null;
  invoice: InvoiceDto | null;
}

interface SalePageDto {
  items: SaleDto[];
  total: number;
  page: number;
  pageSize: number;
}

/** Línea de producto: el precio y el IVA los pone el backend a partir del producto. */
export interface NewSaleInput {
  /** `null` = consumidor final. */
  customerId: number | null;
  items: ((
    | { productId: number; quantity: number }
    | { description: string; quantity: number; unitPrice: number; vatPercentageCode: string }
  ) & { discount?: number })[];
  paymentMethod: PaymentMethod;
  observation?: string;
  /** `AAAA-MM-DD`; vacío = ahora. */
  date?: string;
}

/** Filtros del historial (RF-2.6), con los nombres que espera la API. Los vacíos no se envían. */
export interface SaleFilters {
  from?: string;
  to?: string;
  client?: string;
  product?: string;
  minTotal?: number | null;
  maxTotal?: number | null;
  invoiceType?: '' | 'manual' | 'electronic';
  invoiceStatus?: '' | 'authorized' | 'pending' | 'rejected' | 'none';
}

export type SaleCounts = Record<'all' | 'authorized' | 'pending' | 'rejected' | 'none', number>;

@Injectable({ providedIn: 'root' })
export class SalesService {
  private readonly http = inject(HttpClient);
  private readonly baseUrl = `${environment.apiUrl}/sales`;

  /** Una página del historial (la más reciente primero), filtrada en el servidor. */
  listSales(page: number, search: string, filters: SaleFilters): Observable<{ items: Sale[]; total: number }> {
    const params = this.#params(search, filters).set('page', page).set('pageSize', PAGE_SIZE);
    return this.http
      .get<SalePageDto>(this.baseUrl, { params })
      .pipe(map((result) => ({ items: result.items.map((item) => this.toSale(item)), total: result.total })));
  }

  /** Cuántas ventas hay por estado de factura con esos filtros. */
  countSales(search: string, filters: SaleFilters): Observable<SaleCounts> {
    const { invoiceStatus: _, ...rest } = filters;
    return this.http.get<SaleCounts>(`${this.baseUrl}/counts`, { params: this.#params(search, rest) });
  }

  #params(search: string, filters: SaleFilters): HttpParams {
    let params = new HttpParams();
    for (const [key, value] of Object.entries({ search, ...filters })) {
      if (value !== '' && value !== null && value !== undefined) params = params.set(key, value);
    }
    return params;
  }

  /** Registra la venta: el backend descuenta el stock y guarda el movimiento en una sola transacción. */
  createSale(input: NewSaleInput): Observable<Sale> {
    return this.http.post<SaleDto>(this.baseUrl, this.toBody(input)).pipe(map((dto) => this.toSale(dto)));
  }

  getSale(id: number): Observable<Sale> {
    return this.http.get<SaleDto>(`${this.baseUrl}/${encodeURIComponent(id)}`).pipe(map((dto) => this.toSale(dto)));
  }

  /** Corrige la venta (solo Administrador): el backend anula la original y registra esta. */
  correctSale(id: number, input: NewSaleInput, reason: string): Observable<Sale> {
    return this.http
      .post<SaleDto>(`${this.baseUrl}/${encodeURIComponent(id)}/correct`, { ...this.toBody(input), reason: reason.trim() })
      .pipe(map((dto) => this.toSale(dto)));
  }

  private toBody(input: NewSaleInput) {
    return {
      customerId: input.customerId,
      items: input.items.map((item) => ({ discount: 0, ...item })),
      paymentMethod: input.paymentMethod,
      observation: input.observation?.trim() || null,
      date: input.date || undefined,
    };
  }

  /**
   * Anula la venta (solo Administrador): el backend devuelve el stock y la deja como `anulada`.
   * Una venta con factura autorizada o en proceso no se anula aquí (requiere nota de crédito).
   */
  voidSale(id: number, reason: string): Observable<Sale> {
    return this.http
      .post<SaleDto>(`${this.baseUrl}/${encodeURIComponent(id)}/void`, { reason: reason.trim() })
      .pipe(map((dto) => this.toSale(dto)));
  }

  private toSale(dto: SaleDto): Sale {
    const items: SaleLineItem[] = dto.items.map((item) => ({
      productId: item.productId ?? 0,
      productName: item.productName,
      quantity: item.quantity,
      unitPrice: item.unitPrice,
      subtotal: item.subtotal,
      discount: item.discount,
      vatPercentageCode: item.vatPercentageCode,
    }));

    const sale: Sale = {
      id: dto.id,
      folio: String(dto.number).padStart(6, '0'),
      date: dto.date,
      customerId: dto.customerId,
      customerName: dto.customerName,
      customerIdentification: dto.customerIdentification,
      items,
      subtotal: dto.subtotal,
      ivaAmount: dto.ivaAmount,
      total: dto.total,
      paymentMethod: dto.paymentMethod,
      status: dto.status,
      observation: dto.observation ?? undefined,
      createdBy: dto.createdBy ?? undefined,
    };
    if (dto.invoice) sale.invoice = invoiceFromDto(dto.invoice, sale);
    return sale;
  }
}
