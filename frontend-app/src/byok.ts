/**
 * BYOK (bring your own key): the citizen may paste their own
 * OpenAI API key so chat calls are billed to their account.
 *
 * The key lives only in this browser's localStorage and is sent
 * only as the X-User-Api-Key header on the citizen's own chat
 * request. It is never put in the request body, the chat history,
 * or any analytics. See docs/BYOK.md for the risk discussion
 * (XSS, shared devices, provider billing).
 */

export const BYOK_STORAGE_KEY = 'sevasarthi_byok_key';
export const BYOK_HEADER = 'X-User-Api-Key';

// Same rule the backend enforces: 10-300 chars, no whitespace.
const KEY_RE = /^[A-Za-z0-9][A-Za-z0-9._\-+/=]{9,299}$/;

export interface StorageLike {
  getItem(key: string): string | null;
  setItem(key: string, value: string): void;
  removeItem(key: string): void;
}

function defaultStorage(): StorageLike | null {
  try {
    return globalThis.localStorage ?? null;
  } catch {
    return null; // storage blocked (private mode / policy)
  }
}

export function isValidByokKey(value: string): boolean {
  return KEY_RE.test(value.trim());
}

export function loadByokKey(storage: StorageLike | null = defaultStorage()): string | null {
  if (!storage) return null;
  try {
    const raw = storage.getItem(BYOK_STORAGE_KEY);
    if (!raw) return null;
    const key = raw.trim();
    return isValidByokKey(key) ? key : null;
  } catch {
    return null;
  }
}

/** Save a key. Returns false (and saves nothing) if malformed. */
export function saveByokKey(
  value: string,
  storage: StorageLike | null = defaultStorage(),
): boolean {
  const key = value.trim();
  if (!storage || !isValidByokKey(key)) return false;
  try {
    storage.setItem(BYOK_STORAGE_KEY, key);
    return true;
  } catch {
    return false;
  }
}

export function clearByokKey(storage: StorageLike | null = defaultStorage()): void {
  if (!storage) return;
  try {
    storage.removeItem(BYOK_STORAGE_KEY);
  } catch {
    // Nothing else we can do; the key simply stays until storage clears.
  }
}

/** Display form: bullets + last 4 only. Never render the full key. */
export function maskByokKey(key: string): string {
  return `••••${key.slice(-4)}`;
}

/** Header to merge into the chat request, or {} when no key saved. */
export function byokHeaders(key: string | null): Record<string, string> {
  return key ? { [BYOK_HEADER]: key } : {};
}
