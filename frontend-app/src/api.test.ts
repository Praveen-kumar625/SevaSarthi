import { afterEach, describe, expect, it, vi } from 'vitest';
import { RateLimitError, streamChat } from './api';

afterEach(() => {
  vi.unstubAllGlobals();
});

describe('streamChat', () => {
  it('maps HTTP 429 to RateLimitError', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn(async () => new Response('{"detail":"slow"}', { status: 429 })),
    );
    await expect(
      streamChat([{ role: 'user', content: 'hi' }], 'en', 'conv-1', () => {}, new AbortController().signal),
    ).rejects.toBeInstanceOf(RateLimitError);
  });

  it('caller abort reaches fetch even without AbortSignal.any', async () => {
    // The Stop button signal is linked by hand in api.ts; this proves
    // aborting it aborts the request fetch actually received.
    let seenSignal: AbortSignal | undefined;
    vi.stubGlobal(
      'fetch',
      vi.fn(
        (_url: string, init: RequestInit) =>
          new Promise<Response>((_resolve, reject) => {
            seenSignal = init.signal ?? undefined;
            seenSignal?.addEventListener('abort', () =>
              reject(new DOMException('aborted', 'AbortError')),
            );
          }),
      ),
    );
    const caller = new AbortController();
    const pending = streamChat(
      [{ role: 'user', content: 'hi' }],
      'en',
      'conv-2',
      () => {},
      caller.signal,
    );
    caller.abort();
    await expect(pending).rejects.toMatchObject({ name: 'AbortError' });
    expect(seenSignal?.aborted).toBe(true);
  });

  it('streams SSE deltas and returns the full answer', async () => {
    const body =
      'data: {"choices":[{"delta":{"content":"Namaste "}}]}\n\n' +
      'data: {"choices":[{"delta":{"content":"ji"}}]}\n\n' +
      'data: [DONE]\n\n';
    vi.stubGlobal(
      'fetch',
      vi.fn(async () => new Response(body, { status: 200 })),
    );
    const pieces: string[] = [];
    const answer = await streamChat(
      [{ role: 'user', content: 'hi' }],
      'hi',
      'conv-3',
      (piece) => pieces.push(piece),
      new AbortController().signal,
    );
    expect(answer).toBe('Namaste ji');
    expect(pieces.join('')).toBe('Namaste ji');
  });
});
