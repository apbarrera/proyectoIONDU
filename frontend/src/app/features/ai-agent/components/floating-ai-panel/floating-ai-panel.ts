import { Component, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { RouterLink } from '@angular/router';
import { AiAgentService } from '../../services/ai-agent.service';
import { ProposalCard } from '../proposal-card/proposal-card';
import { Icon } from '../../../../shared/components/icon/icon';
import { AiThinking } from '../ai-thinking/ai-thinking';
import { AI_WELCOME_MESSAGE } from '../../models/welcome-message';

@Component({
  selector: 'app-floating-ai-panel',
  imports: [FormsModule, RouterLink, ProposalCard, Icon, AiThinking],
  templateUrl: './floating-ai-panel.html',
  styleUrl: './floating-ai-panel.scss',
})
export class FloatingAiPanel {
  aiAgent = inject(AiAgentService);
  readonly welcome = AI_WELCOME_MESSAGE;

  open = signal(false);
  draft = signal('');
  sending = signal(false);

  toggle(): void {
    this.open.update((v) => !v);
  }

  interactionFor(interactionId: number | undefined) {
    if (!interactionId) return null;
    return this.aiAgent.interactions().find((i) => i.id === interactionId) ?? null;
  }

  send(): void {
    const text = this.draft().trim();
    if (!text || this.sending()) return;

    this.sending.set(true);
    this.draft.set('');
    this.aiAgent.send(text).subscribe(() => this.sending.set(false));
  }
}
