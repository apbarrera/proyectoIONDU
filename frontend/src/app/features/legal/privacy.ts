import { Component, inject } from '@angular/core';
import { RouterLink } from '@angular/router';
import { AuthService } from '../../core/services/auth.service';
import { TenantService } from '../../core/services/tenant.service';

/** Aviso de privacidad (RNF-20). Es público; con sesión, el responsable es la empresa activa. */
@Component({
  selector: 'app-privacy',
  imports: [RouterLink],
  templateUrl: './privacy.html',
  styleUrl: './privacy.scss',
})
export class Privacy {
  private readonly tenants = inject(TenantService);
  private readonly signedIn = inject(AuthService).status() === 'authenticated';

  /** `null` sin sesión: no se muestra una empresa que quedó cargada antes de salir. */
  company = () => (this.signedIn ? this.tenants.tenant() : null);

  constructor() {
    // El interceptor ya muestra el error; la página sigue con el texto general.
    if (this.signedIn) this.tenants.getTenant().subscribe({ error: () => undefined });
  }
}
