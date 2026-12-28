import { HttpErrorResponse } from '@angular/common/http';
import { Component, ElementRef, effect, inject, signal, viewChild } from '@angular/core';
import { MatButtonModule } from '@angular/material/button';
import { MatIconModule } from '@angular/material/icon';
import { RouterLink } from '@angular/router';
import { marked } from 'marked';
import { ChatMessagePayload, ChatService } from '../../services/chat.service';

interface ChatMessage extends ChatMessagePayload {
  id: number;
}

interface SpeechResult {
  transcript: string;
}

interface SpeechRecognitionResult extends Array<SpeechResult> {
  isFinal: boolean;
}

interface SpeechRecognitionEventLike {
  results: ArrayLike<SpeechRecognitionResult>;
}

interface BrowserSpeechRecognition {
  lang: string;
  interimResults: boolean;
  continuous: boolean;
  onresult: ((event: SpeechRecognitionEventLike) => void) | null;
  onerror: ((event: { error: string }) => void) | null;
  onend: (() => void) | null;
  start(): void;
  stop(): void;
}

interface SpeechRecognitionConstructor {
  new(): BrowserSpeechRecognition;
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
  private recognition: BrowserSpeechRecognition | null = null;

  readonly messages = signal<ChatMessage[]>([]);
  readonly draft = signal('');
  readonly sending = signal(false);
  readonly error = signal('');
  readonly copiedMessageId = signal<number | null>(null);
  readonly listening = signal(false);
  readonly voiceError = signal('');
  readonly speakingMessageId = signal<number | null>(null);
  readonly suggestions = [
    'What is today\'s date and current weather in Indore?',
    'Create a research plan for a topic I am exploring',
    'Explain the key differences between two approaches',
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
    this.stopVoice();
    this.messages.set([]);
    this.draft.set('');
    this.error.set('');
    this.copiedMessageId.set(null);
  }

  renderMarkdown(content: string): string {
    return marked.parse(content, { gfm: true, breaks: true, async: false });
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

  speakMessage(message: ChatMessage): void {
    if (!('speechSynthesis' in window)) {
      this.voiceError.set('Read aloud is not supported in this browser.');
      return;
    }
    if (this.speakingMessageId() === message.id) {
      window.speechSynthesis.cancel();
      this.speakingMessageId.set(null);
      return;
    }

    window.speechSynthesis.cancel();
    const utterance = new SpeechSynthesisUtterance(message.content);
    utterance.lang = 'en-IN';
    utterance.onend = () => this.speakingMessageId.set(null);
    utterance.onerror = () => {
      this.speakingMessageId.set(null);
      this.voiceError.set('Could not read this response aloud.');
    };
    this.voiceError.set('');
    this.speakingMessageId.set(message.id);
    window.speechSynthesis.speak(utterance);
  }

  toggleVoiceInput(): void {
    if (this.listening()) {
      this.recognition?.stop();
      return;
    }

    const speechWindow = window as Window & {
      SpeechRecognition?: SpeechRecognitionConstructor;
      webkitSpeechRecognition?: SpeechRecognitionConstructor;
    };
    const Recognition = speechWindow.SpeechRecognition ?? speechWindow.webkitSpeechRecognition;
    if (!Recognition) {
      this.voiceError.set('Voice typing is not supported in this browser. You can type instead.');
      return;
    }

    const recognition = new Recognition();
    recognition.lang = 'en-IN';
    recognition.interimResults = false;
    recognition.continuous = false;
    recognition.onresult = (event) => {
      const transcript = event.results[event.results.length - 1]?.[0]?.transcript?.trim();
      if (transcript) {
        const currentDraft = this.draft().trim();
        this.draft.set(currentDraft ? `${currentDraft} ${transcript}` : transcript);
      }
    };
    recognition.onerror = (event) => {
      this.voiceError.set(event.error === 'not-allowed'
        ? 'Microphone permission was denied. Allow microphone access or type instead.'
        : 'Voice typing could not start. You can type instead.');
      this.listening.set(false);
    };
    recognition.onend = () => {
      this.listening.set(false);
      this.recognition = null;
    };

    this.voiceError.set('');
    this.recognition = recognition;
    this.listening.set(true);
    try {
      recognition.start();
    } catch {
      this.listening.set(false);
      this.recognition = null;
      this.voiceError.set('Voice typing could not start. You can type instead.');
    }
  }

  stopVoice(): void {
    this.recognition?.stop();
    this.recognition = null;
    this.listening.set(false);
    if ('speechSynthesis' in window) window.speechSynthesis.cancel();
    this.speakingMessageId.set(null);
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