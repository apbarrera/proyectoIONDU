import { Injectable, inject } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { Observable, map, tap } from 'rxjs';

import { environment } from '../../../../environments/environment';
import { StockAdjustment } from '../models/adjustment.model';
import { PageDto } from '../../../core/utils/pagination.util';
import { MovementsService } from './movements.service';
import { ProductsService } from './products.service';

interface StockAdjustmentDto {
  id: number;
  productId: number;
  productName: string;
  previousStock: number;
  newStock: number;
  quantityDelta: number;
  reason: string;
  date: string;
  createdBy: string;
}

function toAdjustment(dto: StockAdjustmentDto): StockAdjustment {
  return { ...dto };
}

/** Ajustes al conteo físico (`POST /api/inventory/adjustments`, solo Administrador). */
@Injectable({ providedIn: 'root' })
export class AdjustmentsService {
  private readonly http = inject(HttpClient);
  private readonly movementsApi = inject(MovementsService);
  private readonly products = inject(ProductsService);
  private readonly baseUrl = `${environment.apiUrl}/inventory/adjustments`;

  /**
   * Una página del historial de ajustes. Sale de los movimientos de tipo `ajuste`: el stock
   * anterior es el resultante menos la cantidad (que lleva signo).
   */
  listPage(page: number, search: string): Observable<PageDto<StockAdjustment>> {
    return this.movementsApi.listPage(page, search, 'ajuste').pipe(
      map((result) => ({
        ...result,
        items: result.items.map((m) => ({
          id: m.id,
          productId: m.productId,
          productName: m.productName,
          previousStock: Math.round((m.resultingStock - m.quantity) * 1000) / 1000,
          newStock: m.resultingStock,
          quantityDelta: m.quantity,
          reason: m.reference,
          date: m.date,
          createdBy: m.createdBy,
        })),
      })),
    );
  }

  /** Fija el stock real del producto. Se envía el stock nuevo, no la diferencia. */
  createAdjustment(productId: number, newStock: number, reason: string): Observable<StockAdjustment> {
    return this.http
      .post<StockAdjustmentDto>(this.baseUrl, { productId, newStock, reason: reason.trim() })
      .pipe(
        map(toAdjustment),
        tap(() => this.products.refresh()),
      );
  }
}
