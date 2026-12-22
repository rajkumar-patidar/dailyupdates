import { HttpClient } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { Observable } from 'rxjs';

export interface ChatMessagePayload {
  role: 'user' | 'assistant';
  content: string;
}

export interface ChatReply {
  answer: string;
  requestId: string;
}

@Injectable({ providedIn: 'root' })
export class ChatService {
  private readonly http = inject(HttpClient);

  send(messages: ChatMessagePayload[]): Observable<ChatReply> {
    return this.http.post<ChatReply>('/api/chat', { messages: messages.slice(-12) });
  }
}