export type EmailSecurity = 'ssl' | 'starttls' | 'ninguna';

/** Cuenta IMAP de la empresa. La clave nunca viene en la respuesta. */
export interface EmailInbox {
  server: string;
  port: number;
  security: EmailSecurity;
  username: string;
  folder: string;
  enabled: boolean;
  lastReadAt: string | null;
  lastError: string | null;
}

/** Sin `password` se conserva la clave guardada. */
export type EmailInboxUpdate = Omit<EmailInbox, 'lastReadAt' | 'lastError'> & { password?: string };

export interface EmailInboxTestResult {
  ok: boolean;
  message: string;
}
