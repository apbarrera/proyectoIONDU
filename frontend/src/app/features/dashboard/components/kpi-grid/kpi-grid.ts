import { CurrencyPipe } from '@angular/common';
import { Component, computed, input } from '@angular/core';
import { DashboardSummary } from '../../models/dashboard-summary.model';
import { StatCard } from '../../../../shared/components/stat-card/stat-card';
import { animatedNumber } from '../../../../shared/utils/animated-number';

@Component({
  selector: 'app-kpi-grid',
  imports: [StatCard, CurrencyPipe],
  templateUrl: './kpi-grid.html',
  styleUrl: './kpi-grid.scss',
})
export class KpiGrid {
  summary = input.required<DashboardSummary>();

  // Las cifras cuentan hasta su valor al cargar y al cambiar de período.
  income = animatedNumber(() => this.summary().income);
  expenses = animatedNumber(() => this.summary().expenses);
  profit = animatedNumber(() => this.summary().profit);
  averageTicket = animatedNumber(() => this.summary().averageTicket);
  private salesCountRaw = animatedNumber(() => this.summary().salesCount);
  salesCount = computed(() => Math.round(this.salesCountRaw()));
}
