import { describe, expect, it } from 'vitest';
import {
  BYOK_BASE_URL_HEADER,
  BYOK_BASE_URL_STORAGE_KEY,
  BYOK_HEADER,
  BYOK_MODEL_HEADER,
  BYOK_MODEL_STORAGE_KEY,
  BYOK_PROVIDER_HEADER,
  BYOK_PROVIDER_STORAGE_KEY,
  BYOK_PROVIDERS,
  BYOK_STORAGE_KEY,
  byokHeaders,
  byokProviderLabel,
  clearByokKey,
  isValidByokBaseUrl,
  isValidByokKey,
  isValidByokModel,
  loadByok,
  loadByokKey,
  loadByokProvider,
  maskByokKey,
  saveByok,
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
  it('offers every public-BYOK AURORA provider', () => {
    expect(BYOK_PROVIDERS.map((p) => p.id)).toEqual([
      'openai',
      'gemini',
      'anthropic',
      'openrouter',
      'deepseek',
      'groq',
      'azure_foundry',
      'openai_compatible',
      'ollama',
    ]);
    expect(byokProviderLabel('gemini')).toBe('Google Gemini');
    expect(byokProviderLabel('anthropic')).toBe('Anthropic Claude');
    expect(byokProviderLabel('deepseek')).toBe('DeepSeek');
    expect(byokProviderLabel('groq')).toBe('Groq');
    expect(byokProviderLabel('azure_foundry')).toBe('Azure AI Foundry');
  });
  it('saves key and provider together and clears both', () => {
    const storage = memoryStorage();
    expect(saveByokKey(FAKE_GEMINI_KEY, storage, 'gemini')).toBe(true);
    expect(loadByok(storage)).toEqual({
      key: FAKE_GEMINI_KEY,
      provider: 'gemini',
      baseUrl: null,
      model: null,
    });
    clearByokKey(storage);
    expect(loadByok(storage)).toBeNull();
    expect(storage.data.size).toBe(0);
  });
  it('key saved before the picker existed means OpenAI', () => {
    const storage = memoryStorage();
    storage.setItem(BYOK_STORAGE_KEY, FAKE_KEY);
    expect(loadByokProvider(storage)).toBe('openai');
    expect(loadByok(storage)).toEqual({
      key: FAKE_KEY,
      provider: 'openai',
      baseUrl: null,
      model: null,
    });
  });
  it('ignores a corrupted stored provider', () => {
    const storage = memoryStorage();
    storage.setItem(BYOK_STORAGE_KEY, FAKE_KEY);
    storage.setItem(BYOK_PROVIDER_STORAGE_KEY, 'evil-provider');
    expect(loadByokProvider(storage)).toBe('openai');
  });
  it('headers carry key and provider only when saved', () => {
    expect(
      byokHeaders({ key: FAKE_GEMINI_KEY, provider: 'gemini', baseUrl: null, model: null }),
    ).toEqual({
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

describe('custom-endpoint BYOK (Azure / OpenAI-compatible / Ollama)', () => {
  it('saves Ollama without a key, with endpoint and model, and clears all', () => {
    const storage = memoryStorage();
    expect(
      saveByok(
        { key: null, provider: 'ollama', baseUrl: 'https://ollama.example.com/v1', model: 'gemma3:4b' },
        storage,
      ),
    ).toBe(true);
    expect([...storage.data.keys()].sort()).toEqual(
      [BYOK_BASE_URL_STORAGE_KEY, BYOK_MODEL_STORAGE_KEY, BYOK_PROVIDER_STORAGE_KEY].sort(),
    );
    expect(loadByok(storage)).toEqual({
      key: null,
      provider: 'ollama',
      baseUrl: 'https://ollama.example.com/v1',
      model: 'gemma3:4b',
    });
    clearByokKey(storage);
    expect(loadByok(storage)).toBeNull();
    expect(storage.data.size).toBe(0);
  });

  it('Azure requires a key; fixed providers refuse endpoint/model', () => {
    const storage = memoryStorage();
    expect(
      saveByok(
        { key: null, provider: 'azure_foundry', baseUrl: 'https://myres.services.ai.azure.com/openai/v1' },
        storage,
      ),
    ).toBe(false);
    expect(
      saveByok(
        {
          key: 'fictionalAzureKey1234567890abcdef',
          provider: 'azure_foundry',
          baseUrl: 'https://myres.services.ai.azure.com/openai/v1/responses',
        },
        storage,
      ),
    ).toBe(true);
    expect(loadByok(storage)?.model).toBeNull(); // default mistral-large-latest
    expect(
      saveByok({ key: FAKE_KEY, provider: 'openai', baseUrl: 'https://gw.example.com/v1' }, storage),
    ).toBe(false);
    expect(saveByok({ key: FAKE_KEY, provider: 'deepseek', model: 'deepseek-reasoner' }, storage)).toBe(false);
  });

  it('headers carry endpoint/model and omit an absent key', () => {
    expect(
      byokHeaders({
        key: null,
        provider: 'ollama',
        baseUrl: 'https://ollama.example.com/v1',
        model: 'gemma3:4b',
      }),
    ).toEqual({
      [BYOK_PROVIDER_HEADER]: 'ollama',
      [BYOK_BASE_URL_HEADER]: 'https://ollama.example.com/v1',
      [BYOK_MODEL_HEADER]: 'gemma3:4b',
    });
  });

  it('ignores a corrupted stored endpoint', () => {
    const storage = memoryStorage();
    storage.setItem(BYOK_PROVIDER_STORAGE_KEY, 'ollama');
    storage.setItem(BYOK_BASE_URL_STORAGE_KEY, 'http://localhost:11434');
    expect(loadByok(storage)).toBeNull();
  });
});

describe('isValidByokBaseUrl (client mirror of server SSRF rules)', () => {
  it('accepts public https endpoints', () => {
    expect(isValidByokBaseUrl('https://ollama.example.com/v1', 'ollama')).toBe(true);
    expect(isValidByokBaseUrl('https://gw.example.com:8443/v1', 'openai_compatible')).toBe(true);
    expect(
      isValidByokBaseUrl('https://myres.services.ai.azure.com/openai/v1/responses', 'azure_foundry'),
    ).toBe(true);
    expect(isValidByokBaseUrl('https://myres.openai.azure.com/openai/v1', 'azure_foundry')).toBe(true);
    expect(isValidByokBaseUrl('https://8.8.8.8/v1', 'openai_compatible')).toBe(true);
  });

  it('refuses localhost, private, http, credential and Azure-lookalike URLs', () => {
    const bad: [string, Parameters<typeof isValidByokBaseUrl>[1]][] = [
      ['http://localhost:11434', 'ollama'],
      ['https://localhost:11434/v1', 'ollama'],
      ['http://localhost:8080/v1', 'openai_compatible'],
      ['https://127.0.0.1:11434/v1', 'ollama'],
      ['https://2130706433/v1', 'openai_compatible'],
      ['https://0x7f000001/v1', 'openai_compatible'],
      ['https://10.0.0.5/v1', 'openai_compatible'],
      ['https://192.168.1.5/v1', 'openai_compatible'],
      ['https://169.254.169.254/latest/meta-data', 'openai_compatible'],
      ['https://[::1]/v1', 'ollama'],
      ['http://gw.example.com/v1', 'openai_compatible'],
      ['https://user:pass@gw.example.com/v1', 'openai_compatible'],
      ['https://gw.example.com/v1?x=1', 'openai_compatible'],
      ['https://gw.example.com/v1#frag', 'openai_compatible'],
      ['https://intranet/v1', 'openai_compatible'],
      ['https://host.internal/v1', 'openai_compatible'],
      ['https://gw.example.com:22/v1', 'openai_compatible'],
      ['https://gw.example.com/openai/v1', 'azure_foundry'],
      ['https://myres.services.ai.azure.com.evil.com/openai/v1', 'azure_foundry'],
    ];
    for (const [url, provider] of bad) {
      expect(isValidByokBaseUrl(url, provider), url).toBe(false);
    }
  });
});

describe('isValidByokModel', () => {
  it('accepts real model ids and refuses junk', () => {
    expect(isValidByokModel('gemma3:4b')).toBe(true);
    expect(isValidByokModel('mistral-large-latest')).toBe(true);
    expect(isValidByokModel('custom-model')).toBe(true);
    expect(isValidByokModel('bad model!')).toBe(false);
    expect(isValidByokModel('../traversal')).toBe(false);
    expect(isValidByokModel('a'.repeat(129))).toBe(false);
    expect(isValidByokModel('')).toBe(false);
  });
});

describe('i18n custom-endpoint strings', () => {
  it('endpoint note is honest about localhost in both languages', () => {
    expect(STRINGS.en.byokEndpointNote).toContain('localhost');
    expect(STRINGS.en.byokEndpointNote).toContain('public https');
    expect(STRINGS.hi.byokEndpointNote).toContain('localhost');
    expect(STRINGS.hi.byokBaseUrlLabel).toBeTruthy();
    expect(STRINGS.hi.byokModelLabel).toBeTruthy();
  });
});
