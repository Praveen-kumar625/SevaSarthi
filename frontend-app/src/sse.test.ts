import { describe, expect, it } from 'vitest';
import { parseSseLine, splitSseBuffer } from './sse';
import { SPEECH_LANG, STRINGS } from './i18n';
import { cleanForSpeech } from './speech';

describe('parseSseLine', () => {
  it('extracts delta content', () => {
    const line = 'data: {"choices":[{"delta":{"content":"Namaste"}}]}';
    expect(parseSseLine(line)).toBe('Namaste');
  });
  it('ignores DONE, keep-alives and malformed lines', () => {
    expect(parseSseLine('data: [DONE]')).toBe('');
    expect(parseSseLine(': keep-alive')).toBe('');
    expect(parseSseLine('data: {broken')).toBe('');
    expect(parseSseLine('')).toBe('');
  });
  it('ignores non-string content and tool-call deltas', () => {
    expect(parseSseLine('data: {"choices":[{"delta":{"tool_calls":[]}}]}')).toBe('');
    expect(parseSseLine('data: {"choices":[{"delta":{"content":42}}]}')).toBe('');
  });
});

describe('splitSseBuffer', () => {
  it('keeps the partial tail for the next chunk', () => {
    const { lines, rest } = splitSseBuffer('data: a\n\ndata: b');
    expect(lines).toEqual(['data: a', '']);
    expect(rest).toBe('data: b');
  });
});

describe('i18n parity', () => {
  it('Hindi and English expose identical keys', () => {
    expect(Object.keys(STRINGS.hi).sort()).toEqual(Object.keys(STRINGS.en).sort());
  });
  it('both languages have 5 shortcuts with prompts', () => {
    for (const lang of ['en', 'hi'] as const) {
      expect(STRINGS[lang].shortcuts).toHaveLength(5);
      for (const shortcut of STRINGS[lang].shortcuts) {
        expect(shortcut.label.length).toBeGreaterThan(0);
        expect(shortcut.prompt.length).toBeGreaterThan(0);
      }
    }
  });
  it('speech languages are Indian variants', () => {
    expect(SPEECH_LANG).toEqual({ en: 'en-IN', hi: 'hi-IN' });
  });
  it('demo warning forbids real Aadhaar/OTP in both languages', () => {
    expect(STRINGS.en.demoRest).toContain('Aadhaar');
    expect(STRINGS.hi.demoRest).toContain('आधार');
  });
});

describe('cleanForSpeech', () => {
  it('strips markdown and URLs, splits sentences', () => {
    const chunks = cleanForSpeech('**Namaste.** Visit https://example.gov.in now. Dhanyavaad!');
    expect(chunks.join(' ')).not.toContain('*');
    expect(chunks.join(' ')).not.toContain('http');
    expect(chunks.length).toBeGreaterThan(1);
  });
  it('caps a punctuation-free sentence at word boundaries', () => {
    const chunks = cleanForSpeech('shabd '.repeat(120).trim());
    expect(chunks.length).toBeGreaterThan(1);
    expect(chunks.every((c) => c.length <= 180)).toBe(true);
    expect(chunks.join(' ')).toBe('shabd '.repeat(120).trim());
  });
  it('returns nothing for empty text', () => {
    expect(cleanForSpeech('   ')).toEqual([]);
  });
});
