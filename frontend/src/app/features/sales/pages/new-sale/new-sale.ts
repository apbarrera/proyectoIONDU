import { Component, computed, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { ActivatedRoute, Router } from '@angular/router';
import { Observable, of, switchMap } from 'rxjs';
import { SalesService } from '../../services/sales.service';
import { CustomersApiService, FINAL_CONSUMER_ID } from '../../services/customers-api.service';
import { Customer } from '../../models/customer.model';
import { BillingService } from '../../../billing/services/billing.service';
import { ProductsApiService } from '../../../inventory/services/products-api.service';
import { Product } from '../../../inventory/models/product.model';
import { ToastService } from '../../../../core/services/toast.service';
import { PaymentMethod, Sale } from '../../models/sale.model';
import { PageHeader } from '../../../../shared/components/page-header/page-header';
import { Button } from '../../../../shared/components/button/button';
import { Card } from '../../../../shared/components/card/card';
import { EmptyState } from '../../../../shared/components/empty-state/empty-state';
import { Icon } from '../../../../shared/components/icon/icon';
import { Switch } from '../../../../shared/components/switch/switch';
import { calculateSaleTotals } from '../../utils/sale-totals';

/** `AAAA-MM-DD` en Ecuador, `daysAgo` días atrás. */
function ecuadorDay(daysAgo = 0): string {
  return new Date(Date.now() - daysAgo * 86_400_000).toLocaleDateString('en-CA', { timeZone: 'America/Guayaquil' });
}

interface CartLine {
  /** `null` = concepto libre: no descuenta stock. */
  productId: number | null;
  productName: string;
  unitPrice: number;
  /** `null` mientras el campo está vacío. */
  quantity: number | null;
  availableStock: number;
  vatPercentageCode?: string;
  discount?: number;
}

const ID_PATTERN = /^\d{10}(\d{3})?$/;
const EMAIL_PATTERN = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;

@Component({
  selector: 'app-new-sale',
  imports: [FormsModule, PageHeader, Button, Card, EmptyState, Icon, Switch],
  templateUrl: './new-sale.html',
  styleUrl: './new-sale.scss',
})
export class NewSale {
  private productsApi = inject(ProductsApiService);
  private customersApi = inject(CustomersApiService);
  private salesService = inject(SalesService);
  private billingService = inject(BillingService);
  private toast = inject(ToastService);
  private router = inject(Router);

  private readonly correctingId = Number(inject(ActivatedRoute, { optional: true })?.snapshot.queryParamMap.get('corregir'));
  /** Venta que se está corrigiendo (RF-2.7); `null` en una venta nueva. */
  original = signal<Sale | null>(null);
  reason = signal('');

  products = signal<Product[]>([]);
  productsLoading = signal(true);

  sellableProducts = computed(() => this.products().filter((p) => p.salePrice != null && p.active));

  selectedProductId = signal<number | null>(null);
  customerName = signal('');
  paymentMethod = signal<PaymentMethod>('efectivo');
  observation = signal('');
  submitting = signal(false);

  /** Cada venta nueva se factura electrónicamente salvo que el usuario lo desactive. */
  emitInvoice = signal(true);
  rucOrCedula = signal(FINAL_CONSUMER_ID);
  email = signal('');

  /** Cliente ya registrado para la identificación escrita (autocompleta nombre y correo). */
  foundCustomer = signal<Customer | null>(null);

  cart = signal<CartLine[]>([]);

  conceptDescription = signal('');
  conceptPrice = signal<number | null>(null);
  conceptVat = signal('4');
  canAddConcept = computed(() => !!this.conceptDescription().trim() && (this.conceptPrice() ?? 0) > 0);

  /** Vacío = ahora. El backend admite hasta un año atrás. */
  saleDate = signal('');
  readonly today = ecuadorDay();
  readonly minDate = ecuadorDay(365);

  /** Vista previa con la tarifa de IVA de cada producto (el backend recalcula al registrar). */
  totals = computed(() =>
    calculateSaleTotals(this.cart().map((l) => ({ ...l, quantity: Math.max(l.quantity ?? 0, 0) }))),
  );
  subtotal = computed(() => this.totals().subtotal);
  ivaAmount = computed(() => this.totals().iva);
  total = computed(() => this.totals().total);
  /** Filas de IVA a mostrar: solo las tarifas que generan impuesto. */
  ivaRows = computed(() => this.totals().byRate.filter((r) => r.rate > 0));

  idError = computed(() => {
    if (!this.emitInvoice()) return '';
    return ID_PATTERN.test(this.rucOrCedula().trim()) ? '' : 'Ingresa una cédula (10 dígitos) o un RUC (13 dígitos).';
  });

  emailError = computed(() => {
    const value = this.email().trim();
    if (!this.emitInvoice() || !value) return '';
    return EMAIL_PATTERN.test(value) ? '' : 'El correo no es válido.';
  });

  /** Con factura y un cliente que todavía no existe, hace falta su nombre para registrarlo. */
  nameError = computed(() => {
    if (!this.#needsCustomer() || this.foundCustomer() || this.customerName().trim()) return '';
    return 'Escribe el nombre del cliente para registrarlo.';
  });

  canConfirm = computed(
    () =>
      this.cart().length > 0 &&
      this.cart().every((l) => !this.lineError(l)) &&
      !this.idError() &&
      !this.emailError() &&
      !this.nameError() &&
      (!this.original() || this.reason().trim().length >= 3),
  );

  constructor() {
    this.productsApi.getProducts().subscribe({
      next: (products) => {
        this.products.set(products);
        this.productsLoading.set(false);
        if (this.correctingId) this.#loadOriginal(this.correctingId);
      },
      error: () => this.productsLoading.set(false),
    });
  }

  /** Llena el formulario con la venta a corregir; los productos toman el precio actual. */
  #loadOriginal(id: number): void {
    this.salesService.getSale(id).subscribe({
      next: (sale) => {
        this.original.set(sale);
        this.cart.set(
          sale.items.map((item) => {
            const product = this.products().find((p) => p.id === item.productId);
            return {
              productId: item.productId || null,
              productName: item.productName,
              unitPrice: product?.salePrice ?? item.unitPrice,
              quantity: item.quantity,
              // Al corregir, lo vendido en la original vuelve al stock.
              availableStock: (product?.currentStock ?? 0) + item.quantity,
              vatPercentageCode: item.vatPercentageCode,
              discount: item.discount,
            };
          }),
        );
        this.paymentMethod.set(sale.paymentMethod);
        const day = new Date(sale.date).toLocaleDateString('en-CA', { timeZone: 'America/Guayaquil' });
        this.saleDate.set(day === this.today ? '' : day);
        this.customerName.set(sale.customerId ? sale.customerName : '');
        this.emitInvoice.set(false);
        if (sale.customerIdentification) this.onIdentificationChange(sale.customerIdentification);
      },
      // El interceptor ya mostró el mensaje del backend.
      error: () => undefined,
    });
  }

  /** Al escribir una cédula o RUC completo, busca si el cliente ya existe y lo autocompleta. */
  onIdentificationChange(value: string): void {
    this.rucOrCedula.set(value);
    this.foundCustomer.set(null);

    const id = value.trim();
    if (!ID_PATTERN.test(id) || id === FINAL_CONSUMER_ID) return;

    this.customersApi.lookup(id).subscribe({
      // Ignora la respuesta si el usuario ya cambió el número mientras llegaba.
      next: (customer) => {
        if (customer && this.rucOrCedula().trim() === id) {
          this.foundCustomer.set(customer);
          this.customerName.set(customer.name);
          if (customer.email && !this.email()) this.email.set(customer.email);
        }
      },
      error: () => undefined,
    });
  }

  addToCart(): void {
    const product = this.products().find((p) => p.id === this.selectedProductId());
    if (!product || product.salePrice == null) return;

    this.cart.update((lines) => {
      const existing = lines.find((l) => l.productId === product.id);
      if (existing) {
        return lines.map((l) => (l.productId === product.id ? { ...l, quantity: (l.quantity ?? 0) + 1 } : l));
      }
      return [
        ...lines,
        {
          productId: product.id,
          productName: product.name,
          unitPrice: product.salePrice!,
          quantity: 1,
          availableStock: product.currentStock,
          vatPercentageCode: product.vatPercentageCode,
        },
      ];
    });
    this.selectedProductId.set(null);
  }

  addConcept(): void {
    if (!this.canAddConcept()) return;
    this.cart.update((lines) => [
      ...lines,
      {
        productId: null,
        productName: this.conceptDescription().trim(),
        unitPrice: this.conceptPrice()!,
        quantity: 1,
        availableStock: 0,
        vatPercentageCode: this.conceptVat(),
      },
    ]);
    this.conceptDescription.set('');
    this.conceptPrice.set(null);
  }

  /** Lo escrito se guarda tal cual: si no vale, la línea lo avisa y no se puede cobrar. */
  updateQuantity(index: number, quantity: number | null): void {
    this.cart.update((lines) => lines.map((l, i) => (i === index ? { ...l, quantity } : l)));
  }

  stepQuantity(index: number, delta: 1 | -1): void {
    const next = Math.round(((this.cart()[index].quantity ?? 0) + delta) * 100) / 100;
    if (next > 0) this.updateQuantity(index, next);
  }

  lineError(line: CartLine): string {
    const quantity = line.quantity;
    if (quantity === null || !(quantity > 0)) return 'Escribe una cantidad mayor que 0.';
    if (Math.round(quantity * 100) / 100 !== quantity) return 'Usa máximo 2 decimales.';
    if (line.productId !== null && quantity > line.availableStock) return `Solo quedan ${line.availableStock}.`;
    return '';
  }

  removeFromCart(index: number): void {
    this.cart.update((lines) => lines.filter((_, i) => i !== index));
  }

  confirmSale(): void {
    if (!this.canConfirm() || this.submitting()) return;
    this.submitting.set(true);

    const invoice = this.emitInvoice();
    const email = this.email().trim();

    const original = this.original();

    this.#resolveCustomer(email)
      .pipe(
        switchMap((customer) => {
          const input = {
            // Sin factura no se piden datos del cliente: la corrección conserva el original.
            customerId: customer?.id ?? (invoice ? null : (original?.customerId ?? null)),
            items: this.cart().map((l) => ({
              ...(l.productId !== null
                ? { productId: l.productId, quantity: l.quantity! }
                : {
                    description: l.productName,
                    quantity: l.quantity!,
                    unitPrice: l.unitPrice,
                    vatPercentageCode: l.vatPercentageCode!,
                  }),
              ...(l.discount ? { discount: l.discount } : {}),
            })),
            date: this.saleDate(),
            paymentMethod: this.paymentMethod(),
            observation: this.observation() || undefined,
          };
          return original
            ? this.salesService.correctSale(original.id, input, this.reason())
            : this.salesService.createSale(input);
        }),
      )
      .subscribe({
        next: (sale) => {
          this.toast.success(
            original
              ? `Venta #${original.folio} corregida: ahora es la #${sale.folio} por $${sale.total.toFixed(2)}.`
              : `Venta #${sale.folio} registrada por $${sale.total.toFixed(2)}.`,
          );
          this.submitting.set(false);
          this.router.navigateByUrl('/sales/history');

          // La factura se emite en segundo plano: el historial muestra su estado.
          if (invoice) {
            this.billingService.invoiceSale(sale, email).subscribe({
              next: (result) =>
                result.status === 'autorizada'
                  ? this.toast.success(`Factura ${result.numero} autorizada.`)
                  : result.status === 'rechazada'
                    ? this.toast.error(`Factura ${result.numero} rechazada: ${result.rejectionReason}`)
                    : this.toast.info(`Factura ${result.numero} enviada al SRI; queda pendiente de autorización.`),
              // El interceptor ya mostró el motivo del error.
              error: () => undefined,
            });
          }
        },
        // El interceptor ya mostró el mensaje del backend.
        error: () => this.submitting.set(false),
      });
  }

  #needsCustomer(): boolean {
    const id = this.rucOrCedula().trim();
    return this.emitInvoice() && ID_PATTERN.test(id) && id !== FINAL_CONSUMER_ID;
  }

  /** Cliente de la venta: el registrado, uno nuevo, o `null` para consumidor final. */
  #resolveCustomer(email: string): Observable<Customer | null> {
    if (!this.#needsCustomer()) return of(null);
    const found = this.foundCustomer();
    if (found) return of(found);

    return this.customersApi.findOrCreate({
      identification: this.rucOrCedula().trim(),
      name: this.customerName().trim(),
      email: email || null,
    });
  }
}
