import { afterEach, describe, expect, it, vi } from 'vitest';
import { streamChat } from './api';
import { parseSseLine, splitSseBuffer } from './sse';

// Cycle 17: malformed/adversarial SSE from a broken or hostile
// backend must never crash the citizen page, invent text, or grow
// memory without bound. Well-formed lines around bad ones survive.

afterEach(() => {
  vi.unstubAllGlobals();
});

describe('parseSseLine adversarial inputs', () => {
  it.each([
    'data:',
    'data:   ',
    'data: [DONE] ',
    'data: null',
    'data: 42',
    'data: "text"',
    'data: []',
    'data: {"choices":null}',
    'data: {"choices":"nope"}',
    'data: {"choices":[null]}',
    'data: {"choices":[{"delta":null}]}',
    'data: {"choices":[{"delta":{"content":null}}]}',
    'data: {"choices":[{"delta":{"content":["x"]}}]}',
    'data: {"choices":[{"delta":{"content":{"x":1}}}]}',
    'data: {"choices":[{"delta":{"content":true}}]}',
    'event: message',
    'id: 7',
    ': keep-alive',
    'retry: 1000',
    '',
    '   ',
  ])('returns empty for %j', (line) => {
    expect(parseSseLine(line)).toBe('');
  });

  it('accepts no-space, CRLF, BOM and padded data lines', () => {
    const payload = '{"choices":[{"delta":{"content":"Namaste"}}]}';
    expect(parseSseLine(`data:${payload}`)).toBe('Namaste');
    expect(parseSseLine(`data: ${payload}\r`)).toBe('Namaste');
    expect(parseSseLine(`\uFEFFdata: ${payload}`)).toBe('Namaste');
    expect(parseSseLine(`  data: ${payload}  `)).toBe('Namaste');
  });

  it('keeps Devanagari and escaped newlines inside content intact', () => {
    const line =
      'data: {"choices":[{"delta":{"content":"नमस्ते\\nजी"}}]}';
    expect(parseSseLine(line)).toBe('नमस्ते\nजी');
  });

  it('splitSseBuffer handles CRLF and a lone partial line', () => {
    expect(splitSseBuffer('data: a\r\n\r\ndata: b')).toEqual({
      lines: ['data: a\r', '\r'],
      rest: 'data: b',
    });
    expect(splitSseBuffer('')).toEqual({ lines: [], rest: '' });
    expect(splitSseBuffer('no newline yet')).toEqual({
      lines: [],
      rest: 'no newline yet',
    });
  });
});

function streamResponse(chunks: Uint8Array[]): Response {
  const body = new ReadableStream<Uint8Array>({
    start(controller) {
      for (const chunk of chunks) controller.enqueue(chunk);
      controller.close();
    },
  });
  return new Response(body, { status: 200 });
}

const enc = new TextEncoder();
const sse = (text: string) =>
  `data: {"choices":[{"delta":{"content":${JSON.stringify(text)}}}]}\n\n`;

describe('streamChat adversarial streams', () => {
  it('survives malformed lines between valid ones', async () => {
    const body =
      sse('Namaste ') +
      'data: {broken json\n\n' +
      'garbage line\n' +
      'data: {"choices":[{"delta":{"content":42}}]}\n\n' +
      sse('ji') +
      'data: [DONE]\n\n';
    vi.stubGlobal('fetch', vi.fn(async () => streamResponse([enc.encode(body)])));
    const pieces: string[] = [];
    const answer = await streamChat(
      [{ role: 'user', content: 'hi' }],
      'en',
      'conv-adv-1',
      (piece) => pieces.push(piece),
      new AbortController().signal,
    );
    expect(answer).toBe('Namaste ji');
    expect(pieces.join('')).toBe('Namaste ji');
  });

  it('reassembles a line and a Devanagari character split across chunks', async () => {
    const bytes = enc.encode(sse('नमस्ते') + 'data: [DONE]\n\n');
    // Split inside the first multi-byte character and mid-line.
    const chunks = [bytes.slice(0, 41), bytes.slice(41, 43), bytes.slice(43)];
    vi.stubGlobal('fetch', vi.fn(async () => streamResponse(chunks)));
    const answer = await streamChat(
      [{ role: 'user', content: 'hi' }],
      'hi',
      'conv-adv-2',
      () => {},
      new AbortController().signal,
    );
    expect(answer).toBe('नमस्ते');
  });

  it('handles CRLF stream and a final line without trailing newline', async () => {
    const body =
      sse('Namaste').split('\n').join('\r\n') +
      'data: {"choices":[{"delta":{"content":" ji"}}]}';
    vi.stubGlobal('fetch', vi.fn(async () => streamResponse([enc.encode(body)])));
    const answer = await streamChat(
      [{ role: 'user', content: 'hi' }],
      'en',
      'conv-adv-3',
      () => {},
      new AbortController().signal,
    );
    expect(answer).toBe('Namaste ji');
  });

  it('empty and DONE-only streams resolve empty, never invent text', async () => {
    for (const body of ['', 'data: [DONE]\n\n', ': ping\n\n']) {
      vi.stubGlobal(
        'fetch',
        vi.fn(async () => streamResponse([enc.encode(body)])),
      );
      const answer = await streamChat(
        [{ role: 'user', content: 'hi' }],
        'en',
        'conv-adv-4',
        () => {},
        new AbortController().signal,
      );
      expect(answer).toBe('');
    }
  });

  it('rejects an unbounded line instead of buffering forever', async () => {
    const body = 'data: ' + 'x'.repeat(200_000); // no newline, ever
    vi.stubGlobal('fetch', vi.fn(async () => streamResponse([enc.encode(body)])));
    await expect(
      streamChat(
        [{ role: 'user', content: 'hi' }],
        'en',
        'conv-adv-5',
        () => {},
        new AbortController().signal,
      ),
    ).rejects.toThrow('response-too-large');
  });

  it('rejects an unbounded answer built from many small chunks', async () => {
    const body = sse('shabd '.repeat(100)).repeat(200); // 120k chars
    vi.stubGlobal('fetch', vi.fn(async () => streamResponse([enc.encode(body)])));
    await expect(
      streamChat(
        [{ role: 'user', content: 'hi' }],
        'en',
        'conv-adv-6',
        () => {},
        new AbortController().signal,
      ),
    ).rejects.toThrow('response-too-large');
  });
});
