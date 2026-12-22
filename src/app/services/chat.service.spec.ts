import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { afterEach, beforeEach, describe, expect, it } from 'vitest';
import { ChatService } from './chat.service';

describe('ChatService', () => {
  let service: ChatService;
  let httpTesting: HttpTestingController;

  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [provideHttpClient(), provideHttpClientTesting()],
    });
    service = TestBed.inject(ChatService);
    httpTesting = TestBed.inject(HttpTestingController);
  });

  afterEach(() => httpTesting.verify());

  it('posts recent conversation messages to the chat API', () => {
    const messages = Array.from({ length: 14 }, (_, index) => ({
      role: index % 2 === 0 ? 'user' as const : 'assistant' as const,
      content: `Message ${index}`,
    }));
    let answer = '';

    service.send(messages).subscribe((reply) => answer = reply.answer);

    const request = httpTesting.expectOne('/api/chat');
    expect(request.request.method).toBe('POST');
    expect(request.request.body.messages).toHaveLength(12);
    expect(request.request.body.messages[0].content).toBe('Message 2');
    request.flush({ answer: 'Hello', requestId: 'test-request' });
    expect(answer).toBe('Hello');
  });
});