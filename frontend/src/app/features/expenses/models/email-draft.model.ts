export type EmailDraftStatus = 'pendiente' | 'convertido' | 'descartado';

/** Factura encontrada en el correo (`/api/expense-drafts`), pendiente de que alguien la confirme. */
export interface ExpenseDraft {
  id: number;
  receivedAt: string | null;
  fromAddress: string | null;
  subject: string | null;
  supplierRuc: string | null;
  supplierName: string | null;
  receiptNumber: string | null;
  /** `AAAA-MM-DD` */
  issueDate: string | null;
  subtotal: number | null;
  ivaAmount: number | null;
  total: number | null;
  lines: { description: string; quantity: number; total: number }[];
  status: EmailDraftStatus;
  expenseId: number | null;
}
