import type { Lang } from './i18n';
import { byokHeaders, loadByok } from './byok';
import { parseSseLine, splitSseBuffer } from './sse';

export interface ChatMessage {
  role: 'user' | 'assistant';
  content: string;
}

export class RateLimitError extends Error {
  constructor() {
    super('rate-limit');
    this.name = 'RateLimitError';
  }
}

export class TimeoutError extends Error {
  constructor() {
    super('timeout');
    this.name = 'TimeoutError';
  }
}

/** The server rejected the saved BYOK settings (HTTP 422). */
export class ByokKeyError extends Error {
  constructor() {
    super('byok-key');
    this.name = 'ByokKeyError';
  }
}

const TIMEOUT_MS = 60_000;
// A broken/hostile backend must not grow the page without bound:
// one SSE line and the whole answer are both capped well above any
// real citizen reply (a few sentences, spoken aloud).
const MAX_SSE_BUFFER_CHARS = 65_536;
const MAX_ANSWER_CHARS = 32_768;

const API_BASE = (import.meta.env.VITE_API_BASE_URL || '').replace(/\/$/, '');

/**
 * Stream one reply from the existing FastAPI endpoint.
 * Contract (unchanged backend): POST /v1/chat/completions with
 * { messages, stream: true, elevenlabs_extra_body: { language, conversation_id } }
 * and Server-Sent Events carrying OpenAI-style delta chunks.
 * Calls onDelta with each text piece as it arrives; resolves with the
 * full answer text.
 */
export async function streamChat(
  history: ChatMessage[],
  language: Lang,
  conversationId: string,
  onDelta: (text: string) => void,
  signal: AbortSignal,
): Promise<string> {
  // Combine the caller's abort (Stop button) with a hard timeout so a
  // sleeping free-tier backend cannot leave the citizen waiting forever.
  const timeout = new AbortController();
  const timer = setTimeout(() => timeout.abort(), TIMEOUT_MS);
  // Link the caller's Stop signal into the same controller by hand:
  // AbortSignal.any is missing in older browsers, and falling back
  // to the caller's signal alone would silently drop the timeout.
  const onCallerAbort = () => timeout.abort();
  if (signal.aborted) timeout.abort();
  else signal.addEventListener('abort', onCallerAbort, { once: true });
  const cleanup = () => {
    clearTimeout(timer);
    signal.removeEventListener('abort', onCallerAbort);
  };
  let res: Response;
  try {
    res = await fetch(`${API_BASE}/v1/chat/completions`, {
      method: 'POST',
      // BYOK: the citizen's own key + provider (plus endpoint/model
      // for custom providers) ride only on this request's headers —
      // never in the body or chat history.
      headers: { 'Content-Type': 'application/json', ...byokHeaders(loadByok()) },
      body: JSON.stringify({
        messages: history.slice(-20),
        stream: true,
        elevenlabs_extra_body: { language, conversation_id: conversationId },
      }),
      signal: timeout.signal,
    });
  } catch (err) {
    cleanup();
    if (timeout.signal.aborted && !signal.aborted) throw new TimeoutError();
    throw err;
  }
  if (res.status === 429) { cleanup(); throw new RateLimitError(); }
  if (res.status === 422) {
    // Read the body before cleanup, so the timeout still covers it.
    const detail = await res.json().then((j) => String(j?.detail ?? '')).catch(() => '');
    cleanup();
    if (detail.includes('API key')) throw new ByokKeyError();
    throw new Error('http 422');
  }
  if (!res.ok || !res.body) { cleanup(); throw new Error(`http ${res.status}`); }

  const reader = res.body.getReader();
  const decoder = new TextDecoder();
  let buffer = '';
  let answer = '';

  const handleLine = (line: string) => {
    const piece = parseSseLine(line);
    if (piece) {
      if (answer.length + piece.length > MAX_ANSWER_CHARS) {
        throw new Error('response-too-large');
      }
      answer += piece;
      onDelta(piece);
    }
  };

  try {
    for (;;) {
      const { done, value } = await reader.read();
      if (done) break;
      buffer += decoder.decode(value, { stream: true });
      const split = splitSseBuffer(buffer);
      buffer = split.rest;
      if (buffer.length > MAX_SSE_BUFFER_CHARS) {
        throw new Error('response-too-large');
      }
      for (const line of split.lines) handleLine(line);
    }
  } catch (err) {
    void reader.cancel().catch(() => undefined);
    if (timeout.signal.aborted && !signal.aborted) throw new TimeoutError();
    throw err;
  } finally {
    cleanup();
  }
  // Flush any multi-byte character split across the last chunks
  // (Devanagari is 3 bytes per character in UTF-8).
  buffer += decoder.decode();
  if (buffer.trim()) handleLine(buffer);
  return answer.trim();
}
