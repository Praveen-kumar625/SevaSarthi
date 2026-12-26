/**
 * BYOK (bring your own key): the citizen may paste their own API
 * key — OpenAI, Google Gemini, Anthropic Claude or OpenRouter,
 * like AURORA's provider picker — so chat calls are billed to
 * their account.
 *
 * The key and chosen provider live only in this browser's
 * localStorage and are sent only as the X-User-Api-Key and
 * X-User-Api-Provider headers on the citizen's own chat request.
 * They are never put in the request body, the chat history, or
 * any analytics. The server allowlists the provider endpoints;
 * there is no user-chosen model or base URL. See docs/BYOK.md
 * for the risk discussion (XSS, shared devices, billing).
 */

export const BYOK_STORAGE_KEY = 'sevasarthi_byok_key';
export const BYOK_PROVIDER_STORAGE_KEY = 'sevasarthi_byok_provider';
export const BYOK_HEADER = 'X-User-Api-Key';
export const BYOK_PROVIDER_HEADER = 'X-User-Api-Provider';

export type ByokProvider = 'openai' | 'gemini' | 'anthropic' | 'openrouter';

/** Same provider choices (and order) as AURORA's settings picker. */
export const BYOK_PROVIDERS: { id: ByokProvider; label: string }[] = [
  { id: 'openai', label: 'OpenAI' },
  { id: 'gemini', label: 'Google Gemini' },
  { id: 'anthropic', label: 'Anthropic Claude' },
  { id: 'openrouter', label: 'OpenRouter' },
];

export function isByokProvider(value: string | null): value is ByokProvider {
  return BYOK_PROVIDERS.some((p) => p.id === value);
}

export function byokProviderLabel(provider: ByokProvider): string {
  return BYOK_PROVIDERS.find((p) => p.id === provider)?.label ?? 'OpenAI';
}

// Same rule the backend enforces: 10-300 chars, no whitespace.
// Covers sk-... (OpenAI/Claude/OpenRouter) and AIza... (Gemini).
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

/**
 * Saved provider choice. A key saved before the picker existed has
 * no provider stored and means OpenAI, as it did then.
 */
export function loadByokProvider(
  storage: StorageLike | null = defaultStorage(),
): ByokProvider {
  if (!storage) return 'openai';
  try {
    const raw = storage.getItem(BYOK_PROVIDER_STORAGE_KEY);
    return isByokProvider(raw) ? raw : 'openai';
  } catch {
    return 'openai';
  }
}

export interface SavedByok {
  key: string;
  provider: ByokProvider;
}

/** Saved key + provider together, or null when no key is saved. */
export function loadByok(
  storage: StorageLike | null = defaultStorage(),
): SavedByok | null {
  const key = loadByokKey(storage);
  return key ? { key, provider: loadByokProvider(storage) } : null;
}

/** Save a key (and its provider). False (saves nothing) if malformed. */
export function saveByokKey(
  value: string,
  storage: StorageLike | null = defaultStorage(),
  provider: ByokProvider = 'openai',
): boolean {
  const key = value.trim();
  if (!storage || !isValidByokKey(key) || !isByokProvider(provider)) return false;
  try {
    storage.setItem(BYOK_STORAGE_KEY, key);
    storage.setItem(BYOK_PROVIDER_STORAGE_KEY, provider);
    return true;
  } catch {
    return false;
  }
}

export function clearByokKey(storage: StorageLike | null = defaultStorage()): void {
  if (!storage) return;
  try {
    storage.removeItem(BYOK_STORAGE_KEY);
    storage.removeItem(BYOK_PROVIDER_STORAGE_KEY);
  } catch {
    // Nothing else we can do; the key simply stays until storage clears.
  }
}

/** Display form: bullets + last 4 only. Never render the full key. */
export function maskByokKey(key: string): string {
  return `••••${key.slice(-4)}`;
}

/** Headers to merge into the chat request, or {} when no key saved. */
export function byokHeaders(saved: SavedByok | string | null): Record<string, string> {
  if (!saved) return {};
  if (typeof saved === 'string') return { [BYOK_HEADER]: saved };
  return { [BYOK_HEADER]: saved.key, [BYOK_PROVIDER_HEADER]: saved.provider };
}
