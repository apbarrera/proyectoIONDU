import { Component, computed, inject, signal } from '@angular/core';
import { FormBuilder, ReactiveFormsModule, Validators } from '@angular/forms';
import { RouterLink } from '@angular/router';
import { ExpenseInboxService } from '../../services/expense-inbox.service';
import { ExpensesService } from '../../services/expenses.service';
import { ExpenseDraft } from '../../models/email-draft.model';
import { ExpensePaymentMethod } from '../../models/expense.model';
import { AuthService } from '../../../../core/services/auth.service';
import { ToastService } from '../../../../core/services/toast.service';
import { ConfirmDialogService } from '../../../../core/services/confirm-dialog.service';
import { apiErrorCode } from '../../../../core/utils/api-error.util';
import { PageHeader } from '../../../../shared/components/page-header/page-header';
import { Button } from '../../../../shared/components/button/button';
import { EmptyState } from '../../../../shared/components/empty-state/empty-state';
import { Modal } from '../../../../shared/components/modal/modal';
import { FormField } from '../../../../shared/components/form-field/form-field';

@Component({
  selector: 'app-email-drafts',
  imports: [ReactiveFormsModule, RouterLink, PageHeader, Button, EmptyState, Modal, FormField],
  templateUrl: './email-drafts.html',
  styleUrl: './email-drafts.scss',
})
export class EmailDrafts {
  private inbox = inject(ExpenseInboxService);
  private expenses = inject(ExpensesService);
  private toast = inject(ToastService);
  private confirmDialog = inject(ConfirmDialogService);
  private auth = inject(AuthService);
  private fb = inject(FormBuilder);

  drafts = this.inbox.drafts;
  categories = this.expenses.categories;
  isAdmin = computed(() => this.auth.isAdmin());
  loading = signal(true);
  loadError = signal(false);
  saving = signal(false);

  reviewing = signal<ExpenseDraft | null>(null);

  form = this.fb.nonNullable.group({
    categoryId: [0, Validators.min(1)],
    total: [0, [Validators.required, Validators.min(0.01)]],
    description: ['', Validators.maxLength(1000)],
    paymentMethod: ['transferencia' as ExpensePaymentMethod, Validators.required],
  });

  constructor() {
    this.load();
    // El interceptor ya muestra el motivo si falla.
    this.expenses.loadCategories().subscribe({ error: () => undefined });
  }

  load(): void {
    this.loading.set(true);
    this.loadError.set(false);
    this.inbox.loadDrafts().subscribe({
      next: () => this.loading.set(false),
      error: () => {
        this.loading.set(false);
        this.loadError.set(true);
      },
    });
  }

  open(draft: ExpenseDraft): void {
    this.reviewing.set(draft);
    this.form.reset({
      categoryId: 0,
      total: draft.total ?? 0,
      description: '',
      paymentMethod: 'transferencia',
    });
  }

  close(): void {
    this.reviewing.set(null);
  }

  confirm(): void {
    const draft = this.reviewing();
    if (!draft || this.saving()) return;
    if (this.form.invalid) {
      this.form.markAllAsTouched();
      return;
    }
    const raw = this.form.getRawValue();
    this.saving.set(true);
    this.inbox
      .confirmDraft(draft.id, {
        categoryId: Number(raw.categoryId),
        total: raw.total,
        description: raw.description.trim() || undefined,
        paymentMethod: raw.paymentMethod,
      })
      .subscribe({
        next: () => {
          this.saving.set(false);
          this.toast.success('Gasto registrado desde la factura recibida.');
          this.close();
        },
        error: (error: unknown) => {
          this.saving.set(false);
          // Otra persona ya lo resolvió: se actualiza la lista.
          if (apiErrorCode(error) === 'DRAFT_NOT_PENDING') {
            this.close();
            this.load();
          }
        },
      });
  }

  discard(draft: ExpenseDraft): void {
    this.confirmDialog
      .confirm({
        title: 'Descartar factura detectada',
        message: `¿Descartar la factura de "${draft.supplierName ?? 'proveedor desconocido'}"? No se creará ningún gasto.`,
        danger: true,
      })
      .subscribe((confirmed) => {
        if (!confirmed) return;
        this.inbox.discardDraft(draft.id).subscribe({
          next: () => this.toast.info('Factura descartada.'),
          error: () => this.load(),
        });
      });
  }
}
