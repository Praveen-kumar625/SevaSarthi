import { describe, expect, it } from 'vitest';
import {
  BYOK_HEADER,
  BYOK_PROVIDER_HEADER,
  BYOK_PROVIDER_STORAGE_KEY,
  BYOK_PROVIDERS,
  BYOK_STORAGE_KEY,
  byokHeaders,
  byokProviderLabel,
  clearByokKey,
  isValidByokKey,
  loadByok,
  loadByokKey,
  loadByokProvider,
  maskByokKey,
  saveByokKey,
  type StorageLike,
} from './byok';
import { STRINGS } from './i18n';

const FAKE_KEY = 'sk-proj-fictionalBYOKkey1234567890abcd';
const FAKE_GEMINI_KEY = 'AIzaFictionalGeminiKey1234567890abcd';

function memoryStorage(): StorageLike & { data: Map<string, string> } {
  const data = new Map<string, string>();
  return {
    data,
    getItem: (k) => data.get(k) ?? null,
    setItem: (k, v) => void data.set(k, v),
    removeItem: (k) => void data.delete(k),
  };
}

describe('isValidByokKey', () => {
  it('accepts OpenAI-style keys and trims paste whitespace', () => {
    expect(isValidByokKey(FAKE_KEY)).toBe(true);
    expect(isValidByokKey(`  ${FAKE_KEY}  `)).toBe(true);
  });
  it('rejects short, spaced, quoted and over-long values', () => {
    expect(isValidByokKey('short')).toBe(false);
    expect(isValidByokKey('sk-proj-has space in it12345')).toBe(false);
    expect(isValidByokKey("sk-proj-quote'injection123")).toBe(false);
    expect(isValidByokKey('a'.repeat(301))).toBe(false);
    expect(isValidByokKey('')).toBe(false);
  });
});

describe('storage round-trip', () => {
  it('saves under the agreed localStorage name only', () => {
    const storage = memoryStorage();
    expect(saveByokKey(FAKE_KEY, storage)).toBe(true);
    expect([...storage.data.keys()].sort()).toEqual(
      [BYOK_PROVIDER_STORAGE_KEY, BYOK_STORAGE_KEY].sort(),
    );
    expect(loadByokKey(storage)).toBe(FAKE_KEY);
  });
  it('refuses to save a malformed key', () => {
    const storage = memoryStorage();
    expect(saveByokKey('not a key', storage)).toBe(false);
    expect(loadByokKey(storage)).toBeNull();
  });
  it('clear removes the key', () => {
    const storage = memoryStorage();
    saveByokKey(FAKE_KEY, storage);
    clearByokKey(storage);
    expect(loadByokKey(storage)).toBeNull();
  });
  it('ignores a corrupted stored value', () => {
    const storage = memoryStorage();
    storage.setItem(BYOK_STORAGE_KEY, 'has spaces and is not a key');
    expect(loadByokKey(storage)).toBeNull();
  });
  it('survives unavailable storage', () => {
    expect(loadByokKey(null)).toBeNull();
    expect(saveByokKey(FAKE_KEY, null)).toBe(false);
    expect(() => clearByokKey(null)).not.toThrow();
  });
});

describe('mask and header', () => {
  it('mask shows last 4 only', () => {
    const mask = maskByokKey(FAKE_KEY);
    expect(mask).toBe('••••abcd');
    expect(mask).not.toContain('fictional');
  });
  it('header present only when a key is saved', () => {
    expect(byokHeaders(FAKE_KEY)).toEqual({ [BYOK_HEADER]: FAKE_KEY });
    expect(byokHeaders(null)).toEqual({});
  });
});


describe('multi-provider BYOK', () => {
  it('offers OpenAI, Google Gemini, Anthropic Claude and OpenRouter', () => {
    expect(BYOK_PROVIDERS.map((p) => p.id)).toEqual([
      'openai',
      'gemini',
      'anthropic',
      'openrouter',
    ]);
    expect(byokProviderLabel('gemini')).toBe('Google Gemini');
    expect(byokProviderLabel('anthropic')).toBe('Anthropic Claude');
  });
  it('saves key and provider together and clears both', () => {
    const storage = memoryStorage();
    expect(saveByokKey(FAKE_GEMINI_KEY, storage, 'gemini')).toBe(true);
    expect(loadByok(storage)).toEqual({ key: FAKE_GEMINI_KEY, provider: 'gemini' });
    clearByokKey(storage);
    expect(loadByok(storage)).toBeNull();
    expect(storage.data.size).toBe(0);
  });
  it('key saved before the picker existed means OpenAI', () => {
    const storage = memoryStorage();
    storage.setItem(BYOK_STORAGE_KEY, FAKE_KEY);
    expect(loadByokProvider(storage)).toBe('openai');
    expect(loadByok(storage)).toEqual({ key: FAKE_KEY, provider: 'openai' });
  });
  it('ignores a corrupted stored provider', () => {
    const storage = memoryStorage();
    storage.setItem(BYOK_STORAGE_KEY, FAKE_KEY);
    storage.setItem(BYOK_PROVIDER_STORAGE_KEY, 'evil-provider');
    expect(loadByokProvider(storage)).toBe('openai');
  });
  it('headers carry key and provider only when saved', () => {
    expect(byokHeaders({ key: FAKE_GEMINI_KEY, provider: 'gemini' })).toEqual({
      [BYOK_HEADER]: FAKE_GEMINI_KEY,
      [BYOK_PROVIDER_HEADER]: 'gemini',
    });
    expect(byokHeaders(null)).toEqual({});
  });
});

describe('i18n BYOK strings', () => {
  it('warning covers browser-only storage and never-share in both languages', () => {
    expect(STRINGS.en.byokWarning).toContain('stays in this browser');
    expect(STRINGS.en.byokWarning).toContain('never share');
    expect(STRINGS.hi.byokWarning).toContain('ब्राउज़र');
    expect(STRINGS.hi.byokWarning).toContain('किसी को न दें');
  });
});
