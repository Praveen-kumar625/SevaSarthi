/**
 * BYOK (bring your own key): the citizen may paste their own API
 * key — OpenAI, Google Gemini, Anthropic Claude, OpenRouter,
 * DeepSeek or Groq, like AURORA's provider picker — so chat calls
 * are billed to their account. Azure AI Foundry, a generic
 * OpenAI-compatible endpoint and Ollama are also offered; those
 * have no single public endpoint, so the citizen additionally
 * supplies their endpoint base URL and optionally a model (key
 * optional for OpenAI-compatible/Ollama, required for Azure).
 *
 * Everything lives only in this browser's localStorage and is sent
 * only as X-User-Api-* headers on the citizen's own chat request.
 * It is never put in the request body, the chat history, or any
 * analytics. The server re-validates everything (fixed providers
 * only ever reach their own endpoint; custom endpoints must be
 * public https — AURORA's http://localhost defaults cannot reach
 * the citizen's machine from the public server). See docs/BYOK.md
 * for the risk discussion (XSS, shared devices, billing).
 */

export const BYOK_STORAGE_KEY = 'sevasarthi_byok_key';
export const BYOK_PROVIDER_STORAGE_KEY = 'sevasarthi_byok_provider';
export const BYOK_BASE_URL_STORAGE_KEY = 'sevasarthi_byok_base_url';
export const BYOK_MODEL_STORAGE_KEY = 'sevasarthi_byok_model';
export const BYOK_HEADER = 'X-User-Api-Key';
export const BYOK_PROVIDER_HEADER = 'X-User-Api-Provider';
export const BYOK_BASE_URL_HEADER = 'X-User-Api-Base-Url';
export const BYOK_MODEL_HEADER = 'X-User-Api-Model';

export type ByokProvider =
  | 'openai'
  | 'gemini'
  | 'anthropic'
  | 'openrouter'
  | 'deepseek'
  | 'groq'
  | 'azure_foundry'
  | 'openai_compatible'
  | 'ollama';

export interface ByokProviderInfo {
  id: ByokProvider;
  label: string;
  /** Citizen supplies endpoint base URL (+ optional model). */
  custom: boolean;
  /** Custom endpoint may be used without an API key. */
  keyOptional: boolean;
  /** Model used when the citizen does not name one (custom only). */
  defaultModel?: string;
  baseUrlPlaceholder?: string;
}

/** Same provider choices as AURORA's settings picker (public-BYOK ones). */
export const BYOK_PROVIDERS: ByokProviderInfo[] = [
  { id: 'openai', label: 'OpenAI', custom: false, keyOptional: false },
  { id: 'gemini', label: 'Google Gemini', custom: false, keyOptional: false },
  { id: 'anthropic', label: 'Anthropic Claude', custom: false, keyOptional: false },
  { id: 'openrouter', label: 'OpenRouter', custom: false, keyOptional: false },
  { id: 'deepseek', label: 'DeepSeek', custom: false, keyOptional: false },
  { id: 'groq', label: 'Groq', custom: false, keyOptional: false },
  {
    id: 'azure_foundry',
    label: 'Azure AI Foundry',
    custom: true,
    keyOptional: false,
    defaultModel: 'mistral-large-latest',
    baseUrlPlaceholder: 'https://<resource>.services.ai.azure.com/openai/v1',
  },
  {
    id: 'openai_compatible',
    label: 'OpenAI-compatible (custom)',
    custom: true,
    keyOptional: true,
    defaultModel: 'custom-model',
    baseUrlPlaceholder: 'https://your-gateway.example.com/v1',
  },
  {
    id: 'ollama',
    label: 'Ollama (custom endpoint)',
    custom: true,
    keyOptional: true,
    defaultModel: 'gemma3:4b',
    baseUrlPlaceholder: 'https://your-ollama.example.com/v1',
  },
];

export function isByokProvider(value: string | null): value is ByokProvider {
  return BYOK_PROVIDERS.some((p) => p.id === value);
}

export function byokProviderInfo(provider: ByokProvider): ByokProviderInfo {
  return BYOK_PROVIDERS.find((p) => p.id === provider) ?? BYOK_PROVIDERS[0];
}

export function byokProviderLabel(provider: ByokProvider): string {
  return byokProviderInfo(provider).label;
}

export function isCustomByokProvider(provider: ByokProvider): boolean {
  return byokProviderInfo(provider).custom;
}

// Same rules the backend enforces. Key: 10-300 chars, no
// whitespace (covers sk-..., AIza..., gsk_...). Model: 1-128 chars
// of model-id characters, incl. "/" and ":" (gemma3:4b).
const KEY_RE = /^[A-Za-z0-9][A-Za-z0-9._\-+/=]{9,299}$/;
const MODEL_RE = /^[A-Za-z0-9][A-Za-z0-9._:/-]{0,127}$/;
const HOST_LABEL_RE = /^[a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?$/;
const BLOCKED_HOST_SUFFIXES = [
  '.localhost',
  '.local',
  '.internal',
  '.intranet',
  '.lan',
  '.home',
  '.corp',
  '.invalid',
  '.test',
  '.example',
];
const AZURE_HOST_SUFFIXES = ['.services.ai.azure.com', '.openai.azure.com'];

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

export function isValidByokModel(value: string): boolean {
  const model = value.trim();
  return (
    MODEL_RE.test(model) &&
    !model.includes('..') &&
    !model.includes('//') &&
    !/[.:/-]$/.test(model)
  );
}

function isPublicIpv4(host: string): boolean | null {
  const parts = host.split('.');
  if (parts.length !== 4 || !parts.every((p) => /^\d{1,3}$/.test(p))) return null;
  const octets = parts.map(Number);
  if (octets.some((o) => o > 255)) return false;
  // Canonical form only: no leading zeros (0177.0.0.1 tricks).
  if (parts.some((p, i) => p !== String(octets[i]))) return false;
  const [a, b] = octets;
  if (a === 0 || a === 10 || a === 127) return false;
  if (a === 100 && b >= 64 && b <= 127) return false; // CGNAT
  if (a === 169 && b === 254) return false; // link-local / metadata
  if (a === 172 && b >= 16 && b <= 31) return false;
  if (a === 192 && (b === 0 || b === 168)) return false;
  if (a === 198 && (b === 18 || b === 19 || b === 51)) return false;
  if (a === 203 && b === 0) return false; // documentation
  if (a >= 224) return false; // multicast / reserved
  return true;
}

function isPublicIpv6(host: string): boolean {
  const h = host.toLowerCase();
  if (h.startsWith('::ffff:')) {
    const mapped = isPublicIpv4(h.slice('::ffff:'.length));
    return mapped === true;
  }
  // Global unicast is 2000::/3; documentation 2001:db8::/32 excluded.
  const first = parseInt(h.split(':')[0] || '0', 16);
  if (Number.isNaN(first) || first < 0x2000 || first > 0x3fff) return false;
  if (h.startsWith('2001:db8:') || h === '2001:db8::') return false;
  return true;
}

/**
 * Client-side mirror of the server's SSRF rules (the server also
 * checks DNS; this only gives the citizen fast, honest feedback).
 * Public https only: no credentials/query/fragment, no
 * localhost/private/reserved hosts, Azure hosts must be Azure.
 * AURORA's http://localhost defaults are refused here too — from
 * the public server, localhost is not the citizen's machine.
 */
export function isValidByokBaseUrl(value: string, provider: ByokProvider): boolean {
  const raw = value.trim();
  if (!raw || raw.length > 500 || /[\s\\]/.test(raw)) return false;
  let url: URL;
  try {
    url = new URL(raw);
  } catch {
    return false;
  }
  if (url.protocol !== 'https:' || url.username || url.password) return false;
  if (url.search || url.hash) return false;
  if (/[;%]/.test(url.pathname) || url.pathname.includes('//')) return false;
  const authority = raw.split('://')[1]?.split('/')[0] ?? '';
  if (authority.includes('@') || authority.includes('%')) return false;
  const rawHost = authority.startsWith('[')
    ? authority.slice(0, authority.indexOf(']') + 1)
    : authority.split(':')[0];
  // Non-canonical IP spellings (2130706433, 0x7f000001) that the
  // URL parser would silently rewrite: refuse them outright.
  if (/^0x[0-9a-f]+$/i.test(rawHost)) return false;
  if (/^[0-9.]+$/.test(rawHost) && isPublicIpv4(rawHost) === null) return false;

  const host = url.hostname.toLowerCase().replace(/^\[|\]$/g, '');
  if (!host || host.endsWith('.') || host.includes('_')) return false;
  if (!/^[\x00-\x7f]*$/.test(host)) return false;
  const port = url.port ? Number(url.port) : null;
  if (port !== null && port !== 443 && port < 1024) return false;
  if (provider === 'azure_foundry') {
    if (!AZURE_HOST_SUFFIXES.some((suffix) => host.endsWith(suffix))) return false;
    if (port !== null && port !== 443) return false;
  }
  if (host === 'localhost' || BLOCKED_HOST_SUFFIXES.some((s) => host.endsWith(s))) {
    return false;
  }
  if (host.includes(':')) return isPublicIpv6(host);
  const ipv4 = isPublicIpv4(host);
  if (ipv4 !== null) return ipv4;
  const labels = host.split('.');
  return (
    labels.length >= 2 &&
    host.length <= 253 &&
    labels.every((label) => HOST_LABEL_RE.test(label))
  );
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
  /** Null only for key-optional custom providers saved without one. */
  key: string | null;
  provider: ByokProvider;
  /** Custom providers only; null for fixed providers. */
  baseUrl: string | null;
  /** Citizen-chosen model (custom only); null = provider default. */
  model: string | null;
}

/** Saved BYOK config together, or null when nothing usable is saved. */
export function loadByok(
  storage: StorageLike | null = defaultStorage(),
): SavedByok | null {
  if (!storage) return null;
  const provider = loadByokProvider(storage);
  const key = loadByokKey(storage);
  const info = byokProviderInfo(provider);
  if (!info.custom) {
    return key ? { key, provider, baseUrl: null, model: null } : null;
  }
  let baseUrl: string | null = null;
  let model: string | null = null;
  try {
    const rawBase = storage.getItem(BYOK_BASE_URL_STORAGE_KEY)?.trim() ?? '';
    baseUrl = rawBase && isValidByokBaseUrl(rawBase, provider) ? rawBase : null;
    const rawModel = storage.getItem(BYOK_MODEL_STORAGE_KEY)?.trim() ?? '';
    model = rawModel && isValidByokModel(rawModel) ? rawModel : null;
  } catch {
    return null;
  }
  if (!baseUrl) return null;
  if (!info.keyOptional && !key) return null;
  return { key, provider, baseUrl, model };
}

export interface ByokConfigInput {
  key?: string | null;
  provider: ByokProvider;
  baseUrl?: string | null;
  model?: string | null;
}

/**
 * Save a BYOK config. False (saves nothing) when anything is
 * malformed: fixed providers need a key and refuse endpoint/model;
 * custom providers need a public https endpoint, Azure also a
 * key, OpenAI-compatible/Ollama may omit the key.
 */
export function saveByok(
  config: ByokConfigInput,
  storage: StorageLike | null = defaultStorage(),
): boolean {
  if (!storage || !isByokProvider(config.provider)) return false;
  const info = byokProviderInfo(config.provider);
  const key = config.key?.trim() ? config.key.trim() : null;
  const baseUrl = config.baseUrl?.trim() ? config.baseUrl.trim() : null;
  const model = config.model?.trim() ? config.model.trim() : null;
  if (key !== null && !isValidByokKey(key)) return false;
  if (model !== null && !isValidByokModel(model)) return false;
  if (!info.custom) {
    if (!key || baseUrl || model) return false;
  } else {
    if (!baseUrl || !isValidByokBaseUrl(baseUrl, config.provider)) return false;
    if (!info.keyOptional && !key) return false;
  }
  try {
    storage.setItem(BYOK_PROVIDER_STORAGE_KEY, config.provider);
    if (key) storage.setItem(BYOK_STORAGE_KEY, key);
    else storage.removeItem(BYOK_STORAGE_KEY);
    if (info.custom && baseUrl) storage.setItem(BYOK_BASE_URL_STORAGE_KEY, baseUrl);
    else storage.removeItem(BYOK_BASE_URL_STORAGE_KEY);
    if (info.custom && model) storage.setItem(BYOK_MODEL_STORAGE_KEY, model);
    else storage.removeItem(BYOK_MODEL_STORAGE_KEY);
    return true;
  } catch {
    return false;
  }
}

/** Save a key (and its provider). False (saves nothing) if malformed. */
export function saveByokKey(
  value: string,
  storage: StorageLike | null = defaultStorage(),
  provider: ByokProvider = 'openai',
  extra: { baseUrl?: string | null; model?: string | null } = {},
): boolean {
  return saveByok({ key: value, provider, ...extra }, storage);
}

export function clearByokKey(storage: StorageLike | null = defaultStorage()): void {
  if (!storage) return;
  try {
    storage.removeItem(BYOK_STORAGE_KEY);
    storage.removeItem(BYOK_PROVIDER_STORAGE_KEY);
    storage.removeItem(BYOK_BASE_URL_STORAGE_KEY);
    storage.removeItem(BYOK_MODEL_STORAGE_KEY);
  } catch {
    // Nothing else we can do; the key simply stays until storage clears.
  }
}

/** Display form: bullets + last 4 only. Never render the full key. */
export function maskByokKey(key: string): string {
  return `••••${key.slice(-4)}`;
}

/** Headers to merge into the chat request, or {} when nothing saved. */
export function byokHeaders(saved: SavedByok | string | null): Record<string, string> {
  if (!saved) return {};
  if (typeof saved === 'string') return { [BYOK_HEADER]: saved };
  const headers: Record<string, string> = {
    [BYOK_PROVIDER_HEADER]: saved.provider,
  };
  if (saved.key) headers[BYOK_HEADER] = saved.key;
  if (saved.baseUrl) headers[BYOK_BASE_URL_HEADER] = saved.baseUrl;
  if (saved.model) headers[BYOK_MODEL_HEADER] = saved.model;
  return headers;
}
