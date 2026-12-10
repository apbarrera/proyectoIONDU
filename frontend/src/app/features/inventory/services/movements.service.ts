import { Injectable, inject } from '@angular/core';
import { HttpClient, HttpParams } from '@angular/common/http';
import { Observable, map } from 'rxjs';

import { environment } from '../../../../environments/environment';
import { PageDto } from '../../../core/utils/pagination.util';
import { PAGE_SIZE } from '../../../core/utils/paged-list';
import { BackendMovementType, InventoryMovement } from '../models/movement.model';

export interface MovementDto {
  id: number;
  productId: number;
  productName: string;
  unit: string;
  type: BackendMovementType;
  quantity: number;
  resultingStock: number;
  reason: string;
  date: string;
  createdBy: string;
}

export function toMovement(dto: MovementDto): InventoryMovement {
  return {
    id: dto.id,
    productId: dto.productId,
    productName: dto.productName,
    unit: dto.unit,
    type: dto.type,
    quantity: dto.quantity,
    resultingStock: dto.resultingStock,
    reference: dto.reason,
    date: dto.date,
    createdBy: dto.createdBy,
  };
}

export interface ManualMovementInput {
  productId: number;
  type: 'entrada' | 'salida';
  quantity: number;
  reason: string;
}

/** Historial de movimientos y entradas/salidas manuales (`/api/inventory/movements`). */
@Injectable({ providedIn: 'root' })
export class MovementsService {
  private readonly http = inject(HttpClient);
  private readonly baseUrl = `${environment.apiUrl}/inventory/movements`;

  /** Una página del historial, el más reciente primero. */
  listPage(page: number, search: string, type?: BackendMovementType): Observable<PageDto<InventoryMovement>> {
    let params = new HttpParams().set('page', page).set('pageSize', PAGE_SIZE);
    if (search) params = params.set('search', search);
    if (type) params = params.set('type', type);
    return this.http
      .get<PageDto<MovementDto>>(this.baseUrl, { params })
      .pipe(map((result) => ({ ...result, items: result.items.map(toMovement) })));
  }

  /** Entrada o salida manual (RF-4.3). El backend actualiza el stock en la misma transacción. */
  record(input: ManualMovementInput): Observable<InventoryMovement> {
    return this.http.post<MovementDto>(this.baseUrl, input).pipe(map(toMovement));
  }
}
