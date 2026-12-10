import { Component, inject, signal } from '@angular/core';
import { FormBuilder, ReactiveFormsModule, Validators } from '@angular/forms';
import { ExpenseInboxService } from '../../../expenses/services/expense-inbox.service';
import { EmailInbox, EmailInboxTestResult, EmailInboxUpdate, EmailSecurity } from '../../../expenses/models/email-inbox.model';
import { ToastService } from '../../../../core/services/toast.service';
import { ConfirmDialogService } from '../../../../core/services/confirm-dialog.service';
import { PageHeader } from '../../../../shared/components/page-header/page-header';
import { Button } from '../../../../shared/components/button/button';
import { Card } from '../../../../shared/components/card/card';
import { FormField } from '../../../../shared/components/form-field/form-field';

/** Cuenta IMAP de la que el worker lee las facturas de proveedores (solo Administrador). */
@Component({
  selector: 'app-email-inbox-settings',
  imports: [ReactiveFormsModule, PageHeader, Button, Card, FormField],
  templateUrl: './email.html',
  styleUrl: './email.scss',
})
export class EmailInboxSettings {
  private service = inject(ExpenseInboxService);
  private toast = inject(ToastService);
  private confirmDialog = inject(ConfirmDialogService);
  private fb = inject(FormBuilder);

  /** `null` mientras no haya una cuenta guardada. */
  inbox = signal<EmailInbox | null>(null);
  loading = signal(true);
  loadError = signal(false);
  saving = signal(false);
  testing = signal(false);
  testResult = signal<EmailInboxTestResult | null>(null);

  form = this.fb.nonNullable.group({
    server: ['', [Validators.required, Validators.minLength(3), Validators.pattern(/^[A-Za-z0-9.-]+$/)]],
    port: [993, [Validators.required, Validators.min(1), Validators.max(65535)]],
    security: ['ssl' as EmailSecurity, Validators.required],
    username: ['', Validators.required],
    password: [''],
    folder: ['INBOX', Validators.required],
    enabled: [true],
  });

  constructor() {
    this.service.getInbox().subscribe({
      next: (inbox) => {
        this.show(inbox);
        this.loading.set(false);
      },
      error: () => {
        this.loading.set(false);
        this.loadError.set(true);
      },
    });
  }

  save(): void {
    const data = this.read();
    if (!data || this.saving()) return;
    this.saving.set(true);
    this.service.saveInbox(data).subscribe({
      next: (inbox) => {
        this.saving.set(false);
        this.show(inbox);
        this.toast.success('Correo de facturas guardado.');
      },
      error: () => this.saving.set(false),
    });
  }

  test(): void {
    const data = this.read();
    if (!data || this.testing()) return;
    this.testing.set(true);
    this.testResult.set(null);
    this.service.testInbox(data).subscribe({
      next: (result) => {
        this.testing.set(false);
        this.testResult.set(result);
      },
      error: () => this.testing.set(false),
    });
  }

  remove(): void {
    this.confirmDialog
      .confirm({
        title: 'Quitar el correo de facturas',
        message: 'IONDU dejará de leer este correo y borrará la clave guardada.',
        danger: true,
      })
      .subscribe((confirmed) => {
        if (!confirmed) return;
        this.service.deleteInbox().subscribe(() => {
          this.show(null);
          this.form.reset();
          this.toast.info('Correo de facturas quitado.');
        });
      });
  }

  formatDate(iso: string): string {
    return new Date(iso).toLocaleString('es-EC', { timeZone: 'America/Guayaquil' });
  }

  private show(inbox: EmailInbox | null): void {
    this.inbox.set(inbox);
    this.testResult.set(null);
    if (inbox) this.form.reset({ ...inbox, password: '' });
  }

  /** Datos del formulario, o `null` si faltan. La clave solo se envía si se escribió. */
  private read(): EmailInboxUpdate | null {
    const { password, ...raw } = this.form.getRawValue();
    const missingPassword = !this.inbox() && !password;
    if (this.form.invalid || missingPassword) {
      this.form.markAllAsTouched();
      if (missingPassword) this.toast.error('Escribe la clave del correo.');
      return null;
    }
    return {
      ...raw,
      server: raw.server.trim(),
      username: raw.username.trim(),
      folder: raw.folder.trim(),
      ...(password ? { password } : {}),
    };
  }
}
