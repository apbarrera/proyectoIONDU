import { Component, computed, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { RouterLink } from '@angular/router';
import { forkJoin, map, tap } from 'rxjs';
import { SaleCounts, SalesService } from '../../services/sales.service';
import { pagedList } from '../../../../core/utils/paged-list';
import { BillingService } from '../../../billing/services/billing.service';
import { Sale, PaymentMethod } from '../../models/sale.model';
import { Invoice } from '../../../billing/models/invoice.model';
import { INVOICE_STATUS_LABELS, INVOICE_STATUS_TONES } from '../../../billing/models/invoice-status.const';
import { ToastService } from '../../../../core/services/toast.service';
import { AuthService } from '../../../../core/services/auth.service';
import { FormField } from '../../../../shared/components/form-field/form-field';
import { PageHeader } from '../../../../shared/components/page-header/page-header';
import { Button } from '../../../../shared/components/button/button';
import { DataTable, DataTableColumn } from '../../../../shared/components/data-table/data-table';
import { Modal } from '../../../../shared/components/modal/modal';
import { StatusBadge } from '../../../../shared/components/status-badge/status-badge';
import { Icon } from '../../../../shared/components/icon/icon';

const PAYMENT_LABELS: Record<PaymentMethod, string> = {
  efectivo: 'Efectivo',
  tarjeta_debito: 'Tarjeta de débito',
  tarjeta_credito: 'Tarjeta de crédito',
  transferencia: 'Transferencia',
};

type InvoiceFilter = 'all' | 'authorized' | 'pending' | 'rejected' | 'none';

const FILTERS: { value: InvoiceFilter; label: string }[] = [
  { value: 'all', label: 'Todas' },
  { value: 'authorized', label: 'Autorizadas' },
  { value: 'pending', label: 'En proceso' },
  { value: 'rejected', label: 'Rechazadas' },
  { value: 'none', label: 'Sin factura' },
];

/** Filtros de RF-2.6. "Electrónica" es una venta con factura; "manual", sin ella. */
const NO_CRITERIA = {
  from: '',
  to: '',
  client: '',
  product: '',
  min: null as number | null,
  max: null as number | null,
  type: '' as '' | 'manual' | 'electronic',
};

/** Fecha corta y consistente en toda la pantalla: 02/09/2026 09:00. */
function formatDateTime(iso: string): string {
  return new Date(iso).toLocaleString('es-EC', {
    day: '2-digit',
    month: '2-digit',
    year: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
    hour12: false,
  });
}

/** Una venta junto con su factura electrónica (si la tiene). */
export interface SaleRow extends Sale {
  invoice: Invoice | undefined;
}

/** Una venta se anula aquí si no tiene factura o si el SRI la rechazó (si no, va nota de crédito). */
export function canVoid(row: SaleRow): boolean {
  return row.status === 'completada' && (!row.invoice || row.invoice.status === 'rechazada');
}

@Component({
  selector: 'app-sales-history',
  imports: [FormsModule, RouterLink, PageHeader, Button, DataTable, Modal, StatusBadge, Icon, FormField],
  templateUrl: './sales-history.html',
  styleUrl: './sales-history.scss',
})
export class SalesHistory {
  private salesService = inject(SalesService);
  private billingService = inject(BillingService);
  private toast = inject(ToastService);
  private auth = inject(AuthService);

  readonly isAdmin = this.auth.isAdmin;
  readonly canVoid = canVoid;

  readonly filters = FILTERS;
  readonly paymentLabels = PAYMENT_LABELS;
  readonly statusLabels = INVOICE_STATUS_LABELS;
  readonly statusTones = INVOICE_STATUS_TONES;
  readonly trackById = (row: SaleRow): string => String(row.id);

  filter = signal<InvoiceFilter>('all');
  selectedId = signal<number | null>(null);
  busy = signal(false);
  /** Formulario de anulación abierto dentro del detalle. */
  voiding = signal(false);
  voidReason = signal('');

  counts = signal<SaleCounts>({ all: 0, authorized: 0, pending: 0, rejected: 0, none: 0 });
  criteria = signal(NO_CRITERIA);
  hasCriteria = computed(() => this.criteria() !== NO_CRITERIA);

  /** El servidor pagina y filtra; los contadores de las pestañas se piden con cada página. */
  readonly list = pagedList<Sale>((page, search) => {
    const c = this.criteria();
    const filter = this.filter();
    const filters = {
      from: c.from,
      to: c.to,
      client: c.client.trim(),
      product: c.product.trim(),
      minTotal: c.min,
      maxTotal: c.max,
      invoiceType: c.type,
      invoiceStatus: filter === 'all' ? ('' as const) : filter,
    };
    return forkJoin({
      page: this.salesService.listSales(page, search, filters),
      counts: this.salesService.countSales(search, filters),
    }).pipe(
      tap(({ counts }) => this.counts.set(counts)),
      map(({ page: result }) => result),
    );
  });

  rows = computed<SaleRow[]>(() => {
    const invoiceBySale = new Map<number, Invoice>();
    for (const invoice of this.billingService.invoices()) {
      if (invoice.saleId) invoiceBySale.set(invoice.saleId, invoice);
    }
    // La factura emitida en esta sesión es más reciente que la que trajo el historial.
    return this.list.rows().map((sale) => ({ ...sale, invoice: invoiceBySale.get(sale.id) ?? sale.invoice }));
  });

  /** La venta abierta en el detalle; se recalcula sola cuando cambia el estado de su factura. */
  selected = computed(() => this.rows().find((row) => row.id === this.selectedId()) ?? null);

  columns: DataTableColumn<SaleRow>[] = [
    { key: 'folio', header: 'N°', cell: (s) => s.folio, sortable: true },
    { key: 'date', header: 'Fecha', cell: (s) => formatDateTime(s.date), sortable: true },
    { key: 'customerName', header: 'Cliente', cell: (s) => s.customerName, sortable: true },
    { key: 'total', header: 'Total', cell: (s) => `$${s.total.toFixed(2)}`, align: 'right' },
    { key: 'paymentMethod', header: 'Pago', cell: (s) => PAYMENT_LABELS[s.paymentMethod] },
    { key: 'createdBy', header: 'Usuario', cell: (s) => s.createdBy ?? '—', sortable: true },
    {
      key: 'invoice',
      header: 'Factura',
      cell: (s) => (s.status === 'anulada' ? 'Anulada' : s.invoice ? INVOICE_STATUS_LABELS[s.invoice.status] : 'Sin factura'),
      badge: (s) =>
        s.status === 'anulada'
          ? { label: 'Anulada', tone: 'danger' }
          : s.invoice
            ? { label: INVOICE_STATUS_LABELS[s.invoice.status], tone: INVOICE_STATUS_TONES[s.invoice.status] }
            : { label: 'Sin factura', tone: 'neutral' },
    },
  ];

  setFilter(filter: InvoiceFilter): void {
    this.filter.set(filter);
    this.list.reset();
  }

  setCriteria(change: Partial<typeof NO_CRITERIA>): void {
    this.criteria.update((current) => ({ ...current, ...change }));
    this.list.reset(300);
  }

  clearCriteria(): void {
    this.criteria.set(NO_CRITERIA);
    this.list.reset();
  }

  open(row: SaleRow): void {
    this.selectedId.set(row.id);
  }

  close(): void {
    this.selectedId.set(null);
    this.cancelVoid();
  }

  startVoid(): void {
    this.voidReason.set('');
    this.voiding.set(true);
  }

  cancelVoid(): void {
    this.voiding.set(false);
    this.voidReason.set('');
  }

  /** Anula la venta (solo Administrador). El backend devuelve el stock y guarda el motivo. */
  confirmVoid(row: SaleRow): void {
    const reason = this.voidReason().trim();
    if (this.busy() || reason.length < 3) return;
    this.busy.set(true);
    this.salesService.voidSale(row.id, reason).subscribe({
      next: () => {
        this.busy.set(false);
        this.cancelVoid();
        this.list.reload();
        this.toast.success(`Venta #${row.folio} anulada. El stock se devolvió al inventario.`);
      },
      // El interceptor ya mostró el motivo del error.
      error: () => this.busy.set(false),
    });
  }

  /** Emite la factura de una venta registrada sin ella. El cliente sale de la propia venta. */
  issueInvoice(row: SaleRow): void {
    if (this.busy()) return;
    this.busy.set(true);
    this.billingService.invoiceSale(row).subscribe({
      next: (invoice) => {
        this.busy.set(false);
        this.list.reload(); // actualiza los contadores
        if (invoice.status === 'autorizada') this.toast.success(`Factura ${invoice.numero} autorizada.`);
        else if (invoice.status === 'rechazada') this.toast.error(`Factura ${invoice.numero} rechazada.`);
        else this.toast.info(`Factura ${invoice.numero} enviada al SRI; queda pendiente de autorización.`);
      },
      // El interceptor ya mostró el motivo del error.
      error: () => this.busy.set(false),
    });
  }

  downloadRide(row: SaleRow): void {
    if (this.busy()) return;
    this.busy.set(true);
    this.billingService.downloadRide(row.id).subscribe({
      next: (pdf) => {
        this.busy.set(false);
        const url = URL.createObjectURL(pdf);
        window.open(url, '_blank');
        setTimeout(() => URL.revokeObjectURL(url), 60_000);
      },
      error: () => this.busy.set(false),
    });
  }

  formatDate(iso: string): string {
    return formatDateTime(iso);
  }
}
