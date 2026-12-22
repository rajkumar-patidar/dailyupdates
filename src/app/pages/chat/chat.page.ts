import { HttpErrorResponse } from '@angular/common/http';
import { Component, ElementRef, effect, inject, signal, viewChild } from '@angular/core';
import { MatButtonModule } from '@angular/material/button';
import { MatIconModule } from '@angular/material/icon';
import { RouterLink } from '@angular/router';
import { ChatMessagePayload, ChatService } from '../../services/chat.service';

interface ChatMessage extends ChatMessagePayload {
  id: number;
}

@Component({
  selector: 'app-chat-page',
  imports: [MatButtonModule, MatIconModule, RouterLink],
  templateUrl: './chat.page.html',
  styleUrl: './chat.page.scss',
})
export class ChatPage {
  private readonly chatService = inject(ChatService);
  private readonly conversation = viewChild<ElementRef<HTMLDivElement>>('conversation');
  private nextMessageId = 0;

  readonly messages = signal<ChatMessage[]>([]);
  readonly draft = signal('');
  readonly sending = signal(false);
  readonly error = signal('');
  readonly copiedMessageId = signal<number | null>(null);
  readonly suggestions = [
    'How do I check today\'s mandi prices?',
    'What should I look for when grading soybean?',
    'Explain modal price in simple terms',
  ];

  constructor() {
    effect(() => {
      this.messages();
      queueMicrotask(() => {
        const element = this.conversation()?.nativeElement;
        element?.scrollTo({ top: element.scrollHeight, behavior: 'smooth' });
      });
    });
  }

  send(event?: Event): void {
    event?.preventDefault();
    const content = this.draft().trim();
    if (!content || this.sending() || content.length > 4000) return;

    this.messages.update((items) => [...items, this.createMessage('user', content)]);
    this.draft.set('');
    this.requestReply();
  }

  useSuggestion(suggestion: string): void {
    this.draft.set(suggestion);
    this.send();
  }

  onComposerKeydown(event: KeyboardEvent): void {
    if (event.key === 'Enter' && !event.shiftKey && !event.isComposing) {
      this.send(event);
    }
  }

  retry(): void {
    if (!this.sending() && this.messages().at(-1)?.role === 'user') this.requestReply();
  }

  canRetry(): boolean {
    return this.messages().at(-1)?.role === 'user';
  }

  newChat(): void {
    this.messages.set([]);
    this.draft.set('');
    this.error.set('');
    this.copiedMessageId.set(null);
  }

  async copyMessage(message: ChatMessage): Promise<void> {
    try {
      await navigator.clipboard.writeText(message.content);
      this.copiedMessageId.set(message.id);
      window.setTimeout(() => this.copiedMessageId.set(null), 1500);
    } catch {
      this.error.set('Clipboard access is unavailable in this browser.');
    }
  }

  private requestReply(): void {
    this.sending.set(true);
    this.error.set('');
    const history = this.messages().slice(-12).map(({ role, content }) => ({ role, content }));

    this.chatService.send(history).subscribe({
      next: ({ answer }) => {
        this.messages.update((items) => [...items, this.createMessage('assistant', answer)]);
        this.sending.set(false);
      },
      error: (error: unknown) => {
        this.error.set(this.errorMessage(error));
        this.sending.set(false);
      },
    });
  }

  private createMessage(role: ChatMessage['role'], content: string): ChatMessage {
    return { id: ++this.nextMessageId, role, content };
  }

  private errorMessage(error: unknown): string {
    if (error instanceof HttpErrorResponse && typeof error.error?.error === 'string') {
      return error.error.error;
    }
    return 'Could not reach Kisan Mitra. Check your connection and try again.';
  }
}