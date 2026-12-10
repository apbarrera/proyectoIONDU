import { Injectable, inject, signal } from '@angular/core';
import { HttpClient, HttpContext, HttpErrorResponse } from '@angular/common/http';
import { Observable, catchError, of, tap, throwError } from 'rxjs';

import { environment } from '../../../../environments/environment';
import { SKIP_ERROR_TOAST, apiErrorMessage } from '../../../core/utils/api-error.util';
import { ToastService } from '../../../core/services/toast.service';
import { ExpenseDraft } from '../models/email-draft.model';
import { EmailInbox, EmailInboxTestResult, EmailInboxUpdate } from '../models/email-inbox.model';
import { ExpensePaymentMethod } from '../models/expense.model';

export interface ConfirmDraftInput {
  categoryId: number;
  total: number;
  description?: string;
  paymentMethod: ExpensePaymentMethod;
}

/** Facturas recibidas por correo y configuración del buzón (RF-3.2, RF-3.3). */
@Injectable({ providedIn: 'root' })
export class ExpenseInboxService {
  private readonly http = inject(HttpClient);
  private readonly toast = inject(ToastService);
  private readonly draftsUrl = `${environment.apiUrl}/expense-drafts`;
  private readonly inboxUrl = `${environment.apiUrl}/company/email-inbox`;

  #drafts = signal<ExpenseDraft[]>([]);
  /** Borradores pendientes. */
  readonly drafts = this.#drafts.asReadonly();

  loadDrafts(): Observable<ExpenseDraft[]> {
    return this.http.get<ExpenseDraft[]>(this.draftsUrl).pipe(tap((list) => this.#drafts.set(list)));
  }

  /** Crea el gasto (y el proveedor, si no existía) a partir del borrador. */
  confirmDraft(id: number, input: ConfirmDraftInput): Observable<unknown> {
    return this.http.post(`${this.draftsUrl}/${id}/confirm`, input).pipe(tap(() => this.remove(id)));
  }

  discardDraft(id: number): Observable<unknown> {
    return this.http.post(`${this.draftsUrl}/${id}/discard`, null).pipe(tap(() => this.remove(id)));
  }

  /** `null` si la empresa todavía no configura el correo (solo Administrador). */
  getInbox(): Observable<EmailInbox | null> {
    return this.http
      .get<EmailInbox>(this.inboxUrl, { context: new HttpContext().set(SKIP_ERROR_TOAST, true) })
      .pipe(
        catchError((error: unknown) => {
          if (error instanceof HttpErrorResponse && error.status === 404) return of(null);
          this.toast.error(apiErrorMessage(error));
          return throwError(() => error);
        }),
      );
  }

  saveInbox(data: EmailInboxUpdate): Observable<EmailInbox> {
    return this.http.put<EmailInbox>(this.inboxUrl, data);
  }

  /** Prueba la conexión con los datos del formulario sin guardar nada. */
  testInbox(data: EmailInboxUpdate): Observable<EmailInboxTestResult> {
    return this.http.post<EmailInboxTestResult>(`${this.inboxUrl}/test`, data);
  }

  deleteInbox(): Observable<unknown> {
    return this.http.delete(this.inboxUrl);
  }

  private remove(id: number): void {
    this.#drafts.update((list) => list.filter((d) => d.id !== id));
  }
}
