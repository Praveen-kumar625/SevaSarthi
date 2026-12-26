import { useCallback, useEffect, useRef, useState } from 'react';
import {
  CalendarClock,
  CircleHelp,
  FileSearch,
  FileText,
  MessageSquarePlus,
  Mic,
  Send,
  Square,
  TriangleAlert,
  Volume2,
  VolumeX,
} from 'lucide-react';
import { ByokKeyError, RateLimitError, TimeoutError, streamChat, type ChatMessage } from './api';
import {
  BYOK_PROVIDERS,
  byokProviderInfo,
  byokProviderLabel,
  clearByokKey,
  loadByok,
  maskByokKey,
  saveByok,
  type ByokProvider,
} from './byok';
import { SPEECH_LANG, STRINGS, type Lang } from './i18n';
import { getSpeechRecognition, speak, stopSpeaking, type SpeechRecognitionLike } from './speech';

const MAX_CHARS = 2000;
const SHORTCUT_ICONS = [FileSearch, CalendarClock, FileText, TriangleAlert, CircleHelp];

interface Bubble {
  id: number;
  role: 'user' | 'assistant';
  content: string;
  // Language the bubble was written in, so a screen reader does not
  // read an English reply with Hindi pronunciation after a toggle.
  lang: Lang;
}

let nextId = 1;

function newConversationId(): string {
  const c = globalThis.crypto;
  if (c && 'randomUUID' in c) return `citizen-${c.randomUUID()}`;
  return `citizen-${Math.random().toString(36).slice(2, 14)}`;
}

export default function App() {
  const [lang, setLang] = useState<Lang>('en');
  const t = STRINGS[lang];
  const [bubbles, setBubbles] = useState<Bubble[]>([
    { id: 0, role: 'assistant', content: STRINGS.en.hello, lang: 'en' },
  ]);
  const [input, setInput] = useState('');
  const [busy, setBusy] = useState(false);
  const [status, setStatus] = useState('');
  const [voiceReply, setVoiceReply] = useState(false);
  const [listening, setListening] = useState(false);
  const [lastFailed, setLastFailed] = useState('');
  // Final answer only, announced once to screen readers. The streamed
  // bubbles stay aria-live="off" so every token is not read aloud.
  const [announcement, setAnnouncement] = useState('');
  // BYOK: only the masked form is kept in UI state; the full key
  // stays in localStorage and is read by api.ts per request. The
  // endpoint/model are not secrets and may be shown back.
  const [byokInput, setByokInput] = useState('');
  const [byokProvider, setByokProvider] = useState<ByokProvider>(
    () => loadByok()?.provider ?? 'openai',
  );
  const [byokBaseUrl, setByokBaseUrl] = useState(
    () => loadByok()?.baseUrl ?? '',
  );
  const [byokModel, setByokModel] = useState(() => loadByok()?.model ?? '');
  const [byokSaved, setByokSaved] = useState<{
    provider: ByokProvider;
    mask: string | null;
    baseUrl: string | null;
    model: string | null;
  } | null>(() => {
    const saved = loadByok();
    return saved
      ? {
          provider: saved.provider,
          mask: saved.key ? maskByokKey(saved.key) : null,
          baseUrl: saved.baseUrl,
          model: saved.model,
        }
      : null;
  });
  const byokMask = byokSaved?.mask ?? null;
  const byokInfo = byokProviderInfo(byokProvider);

  const historyRef = useRef<ChatMessage[]>([]);
  const conversationIdRef = useRef(newConversationId());
  const abortRef = useRef<AbortController | null>(null);
  const recognitionRef = useRef<SpeechRecognitionLike | null>(null);
  const inputRef = useRef<HTMLTextAreaElement | null>(null);
  const endRef = useRef<HTMLDivElement | null>(null);
  const prevBubbleCountRef = useRef(1);

  useEffect(() => {
    document.documentElement.lang = lang;
  }, [lang]);

  useEffect(() => {
    const goOffline = () => setStatus(STRINGS[lang].offline);
    const goOnline = () => setStatus('');
    window.addEventListener('offline', goOffline);
    window.addEventListener('online', goOnline);
    return () => {
      window.removeEventListener('offline', goOffline);
      window.removeEventListener('online', goOnline);
    };
  }, [lang]);

  useEffect(() => {
    const isNewTurn = bubbles.length !== prevBubbleCountRef.current;
    prevBubbleCountRef.current = bubbles.length;
    const end = endRef.current;
    if (!end) return;
    // Streaming updates must not drag the page down while the citizen
    // has scrolled up to re-read an earlier answer.
    const nearBottom = end.getBoundingClientRect().top <= window.innerHeight + 240;
    if (!isNewTurn && !nearBottom) return;
    const reduced = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
    end.scrollIntoView({ behavior: reduced ? 'auto' : 'smooth', block: 'end' });
  }, [bubbles]);

  // Grow the composer with the text (capped), instead of hiding
  // earlier lines inside a fixed two-row box.
  useEffect(() => {
    const el = inputRef.current;
    if (!el) return;
    el.style.height = 'auto';
    el.style.height = `${Math.min(el.scrollHeight, 130)}px`;
  }, [input]);

  useEffect(
    () => () => {
      abortRef.current?.abort();
      recognitionRef.current?.stop();
      stopSpeaking();
    },
    [],
  );

  const resetChat = useCallback((nextLang: Lang) => {
    abortRef.current?.abort();
    stopSpeaking();
    historyRef.current = [];
    conversationIdRef.current = newConversationId();
    setBubbles([
      { id: nextId++, role: 'assistant', content: STRINGS[nextLang].hello, lang: nextLang },
    ]);
    setAnnouncement('');
    setStatus('');
    setBusy(false);
  }, []);

  const changeLang = (next: Lang) => {
    if (next === lang) return;
    // Keep the conversation; only the interface language changes.
    // The backend receives the new language with the next message.
    setLang(next);
    setStatus(STRINGS[next].languageChanged);
    inputRef.current?.focus();
  };

  const send = useCallback(
    async (prefill?: string) => {
      const value = (prefill ?? input).trim();
      if (busy) return;
      if (!value) {
        setStatus(t.empty);
        inputRef.current?.focus();
        return;
      }
      if (value.length > MAX_CHARS) {
        setStatus(t.tooLong);
        return;
      }
      if (!navigator.onLine) {
        setStatus(t.offline);
        setLastFailed(value);
        return;
      }
      setBusy(true);
      setLastFailed('');
      setInput('');
      setStatus(t.thinking);
      stopSpeaking();

      const userBubble: Bubble = { id: nextId++, role: 'user', content: value, lang };
      const replyId = nextId++;
      setBubbles((prev) => [
        ...prev,
        userBubble,
        { id: replyId, role: 'assistant', content: '…', lang },
      ]);
      historyRef.current = [...historyRef.current, { role: 'user' as const, content: value }].slice(-40);

      const controller = new AbortController();
      abortRef.current = controller;
      let streamed = '';
      // The server streams word by word; repainting the whole bubble
      // list for every word janks low-end phones. Coalesce to one
      // render per animation frame.
      let frame = 0;
      const flushStreamed = () => {
        frame = 0;
        const text = streamed;
        setBubbles((prev) =>
          prev.map((b) => (b.id === replyId ? { ...b, content: text } : b)),
        );
      };
      try {
        const answer = await streamChat(
          historyRef.current,
          lang,
          conversationIdRef.current,
          (piece) => {
            streamed += piece;
            if (!frame) frame = requestAnimationFrame(flushStreamed);
          },
          controller.signal,
        );
        if (frame) cancelAnimationFrame(frame);
        const finalText = answer || t.error;
        setBubbles((prev) =>
          prev.map((b) => (b.id === replyId ? { ...b, content: finalText } : b)),
        );
        historyRef.current = [
          ...historyRef.current,
          { role: 'assistant' as const, content: finalText },
        ].slice(-40);
        setStatus(t.done);
        setAnnouncement(finalText);
        if (voiceReply) speak(finalText, SPEECH_LANG[lang]);
      } catch (err) {
        if (frame) cancelAnimationFrame(frame);
        // Roll the failed user turn out of history so a retry is clean.
        historyRef.current = historyRef.current.slice(0, -1);
        if (err instanceof DOMException && err.name === 'AbortError') {
          setBubbles((prev) =>
            prev.map((b) =>
              b.id === replyId ? { ...b, content: streamed.trim() || t.cancelled } : b,
            ),
          );
          setStatus(t.cancelled);
        } else {
          const message =
            err instanceof RateLimitError
              ? t.limit
              : err instanceof TimeoutError
                ? t.timeout
                : err instanceof ByokKeyError
                  ? t.byokInvalid
                  : t.error;
          setLastFailed(value);
          setBubbles((prev) =>
            prev.map((b) => (b.id === replyId ? { ...b, content: message } : b)),
          );
          setStatus('');
        }
      } finally {
        abortRef.current = null;
        setBusy(false);
        inputRef.current?.focus();
      }
    },
    [busy, input, lang, t, voiceReply],
  );

  const toggleMic = () => {
    if (listening) {
      recognitionRef.current?.stop();
      return;
    }
    const Ctor = getSpeechRecognition();
    if (!Ctor) {
      setStatus(t.micUnsupported);
      return;
    }
    const recognition = new Ctor();
    recognitionRef.current = recognition;
    recognition.lang = SPEECH_LANG[lang];
    recognition.interimResults = true;
    recognition.continuous = false;
    recognition.onstart = () => {
      setListening(true);
      setStatus(t.listening);
    };
    recognition.onresult = (event) => {
      let transcript = '';
      for (let i = 0; i < event.results.length; i += 1) {
        transcript += event.results[i][0].transcript;
      }
      setInput(transcript.slice(0, MAX_CHARS));
    };
    recognition.onerror = (event) => {
      setStatus(
        event.error === 'not-allowed' || event.error === 'service-not-allowed'
          ? t.micDenied
          : t.micFailed,
      );
    };
    recognition.onend = () => {
      setListening(false);
      recognitionRef.current = null;
      setStatus((prev) => (prev === t.listening ? t.heard : prev));
      inputRef.current?.focus();
    };
    try {
      recognition.start();
    } catch {
      setListening(false);
      setStatus(t.micFailed);
    }
  };

  const saveByokSettings = () => {
    const config = {
      key: byokInput.trim() || null,
      provider: byokProvider,
      baseUrl: byokInfo.custom ? byokBaseUrl.trim() || null : null,
      model: byokInfo.custom ? byokModel.trim() || null : null,
    };
    if (!saveByok(config)) {
      setStatus(t.byokInvalid);
      return;
    }
    const summary = {
      provider: byokProvider,
      mask: config.key ? maskByokKey(config.key) : null,
      baseUrl: config.baseUrl,
      model: config.model,
    };
    setByokSaved(summary);
    setByokInput('');
    setStatus(
      `${t.byokSaved} ${byokProviderLabel(byokProvider)}${summary.mask ? ` ${summary.mask}` : ''}`,
    );
  };

  const clearByok = () => {
    clearByokKey();
    setByokSaved(null);
    setByokInput('');
    setByokBaseUrl('');
    setByokModel('');
    setStatus(t.byokRemoved);
  };

  const toggleVoiceReply = () => {
    setVoiceReply((prev) => {
      if (prev) stopSpeaking();
      return !prev;
    });
  };

  return (
    <div className="min-h-[100dvh] overflow-x-clip bg-ivory text-navy">
      <a href="#citizen-main" className="sr-only focus:not-sr-only focus:absolute focus:left-4 focus:top-4 focus:z-50 focus:rounded-full focus:bg-gold focus:px-4 focus:py-2 focus:font-semibold focus:text-[#201a05]">{t.skipToChat}</a>
      <header className="border-b-4 border-gold bg-navy text-ivory">
        <div className="mx-auto max-w-3xl px-4 py-5">
          <h1 className="text-3xl font-bold tracking-wide sm:text-4xl">SevaSarthi</h1>
          <p className="mt-1 text-lg text-goldsoft">{t.tagline}</p>
        </div>
      </header>

      <main id="citizen-main" tabIndex={-1} className="mx-auto max-w-3xl px-4 pb-44 pt-4 focus:outline-none">
        <p className="rounded-xl border border-gold bg-[#fff4cf] px-4 py-3 text-[15px] leading-relaxed">
          <strong>{t.demoStrong}</strong> {t.demoRest}
        </p>

        <div className="mt-4 flex flex-wrap items-center gap-2">
          <span className="font-semibold" id="language-label">
            {t.languageLabel}
          </span>
          <div role="group" aria-labelledby="language-label" className="flex gap-2">
            <button
              type="button"
              aria-pressed={lang === 'en'}
              onClick={() => changeLang('en')}
              className={`min-h-touch rounded-full border px-5 font-semibold ${
                lang === 'en'
                  ? 'border-gold bg-gold text-[#201a05]'
                  : 'border-navy bg-paper text-navy'
              }`}
            >
              English
            </button>
            <button
              type="button"
              aria-pressed={lang === 'hi'}
              onClick={() => changeLang('hi')}
              className={`min-h-touch rounded-full border px-5 font-semibold ${
                lang === 'hi'
                  ? 'border-gold bg-gold text-[#201a05]'
                  : 'border-navy bg-paper text-navy'
              }`}
            >
              हिन्दी
            </button>
          </div>

          <button
            type="button"
            aria-pressed={voiceReply}
            onClick={toggleVoiceReply}
            className={`flex min-h-touch items-center gap-2 rounded-full border px-4 font-semibold ${
              voiceReply
                ? 'border-gold bg-gold text-[#201a05]'
                : 'border-navy bg-paper text-navy'
            }`}
          >
            {voiceReply ? (
              <Volume2 aria-hidden="true" size={20} />
            ) : (
              <VolumeX aria-hidden="true" size={20} />
            )}
            {t.voiceReply}: {voiceReply ? t.on : t.off}
          </button>
          <button
            type="button"
            onClick={stopSpeaking}
            className="flex min-h-touch items-center gap-2 rounded-full border border-navy bg-paper px-4 font-semibold text-navy"
          >
            <Square aria-hidden="true" size={18} />
            {t.stopVoice}
          </button>
          <button
            type="button"
            onClick={() => resetChat(lang)}
            className="flex min-h-touch items-center gap-2 rounded-full border border-navy bg-paper px-4 font-semibold text-navy"
          >
            <MessageSquarePlus aria-hidden="true" size={20} />
            {t.newChat}
          </button>
        </div>

        <details className="mt-4 rounded-xl border border-line bg-paper px-4 py-2">
          <summary className="flex min-h-touch cursor-pointer items-center font-semibold">
            {t.byokTitle}
            {byokSaved ? (
              <span className="ml-2 font-normal text-muted">
                {byokProviderLabel(byokSaved.provider)}
                {byokMask ? ` ${byokMask}` : ''}
              </span>
            ) : null}
          </summary>
          <p id="byok-warning" className="mt-1 text-[15px] leading-relaxed">{t.byokWarning}</p>
          <p id="byok-state" className="mt-2 text-[15px]">
            {byokSaved
              ? `${t.byokSaved} ${byokProviderLabel(byokSaved.provider)}${byokSaved.mask ? ` ${byokSaved.mask}` : ''}${byokSaved.baseUrl ? ` — ${byokSaved.baseUrl}` : ''}${byokSaved.model ? ` (${byokSaved.model})` : ''}`
              : t.byokNone}
          </p>
          {byokInfo.custom ? (
            <p className="mt-1 text-[15px] leading-relaxed">{t.byokEndpointNote}</p>
          ) : null}
          <div className="mt-2 flex flex-wrap items-end gap-2 pb-2">
            <div>
              <label htmlFor="byok-provider" className="font-semibold">
                {t.byokProviderLabel}
              </label>
              <select
                id="byok-provider"
                value={byokProvider}
                onChange={(e) => setByokProvider(e.target.value as ByokProvider)}
                className="mt-1 block min-h-touch rounded-xl border border-[#b9ad8d] bg-white px-4 py-2 text-base text-navy"
              >
                {BYOK_PROVIDERS.map((provider) => (
                  <option key={provider.id} value={provider.id}>
                    {provider.label}
                  </option>
                ))}
              </select>
            </div>
            <div className="min-w-[220px] flex-1">
              <label htmlFor="byok-key" className="font-semibold">
                {`${byokInfo.keyOptional ? t.byokKeyOptional : t.byokLabel} (${byokProviderLabel(byokProvider)})`}
              </label>
              <input
                id="byok-key"
                type="password"
                value={byokInput}
                onChange={(e) => setByokInput(e.target.value)}
                placeholder={t.byokPlaceholder}
                autoComplete="off"
                autoCorrect="off"
                autoCapitalize="none"
                spellCheck={false}
                aria-describedby="byok-warning byok-state"
                className="mt-1 min-h-touch w-full rounded-xl border border-[#b9ad8d] bg-white px-4 py-2 text-base text-navy"
              />
            </div>
            {byokInfo.custom ? (
              <>
                <div className="min-w-[260px] flex-1">
                  <label htmlFor="byok-base-url" className="font-semibold">
                    {t.byokBaseUrlLabel}
                  </label>
                  <input
                    id="byok-base-url"
                    type="url"
                    value={byokBaseUrl}
                    onChange={(e) => setByokBaseUrl(e.target.value)}
                    placeholder={byokInfo.baseUrlPlaceholder}
                    autoComplete="off"
                    autoCorrect="off"
                    autoCapitalize="none"
                    spellCheck={false}
                    aria-describedby="byok-warning byok-state"
                    className="mt-1 min-h-touch w-full rounded-xl border border-[#b9ad8d] bg-white px-4 py-2 text-base text-navy"
                  />
                </div>
                <div className="min-w-[180px]">
                  <label htmlFor="byok-model" className="font-semibold">
                    {t.byokModelLabel}
                  </label>
                  <input
                    id="byok-model"
                    type="text"
                    value={byokModel}
                    onChange={(e) => setByokModel(e.target.value)}
                    placeholder={byokInfo.defaultModel}
                    autoComplete="off"
                    autoCorrect="off"
                    autoCapitalize="none"
                    spellCheck={false}
                    aria-describedby="byok-warning byok-state"
                    className="mt-1 min-h-touch w-full rounded-xl border border-[#b9ad8d] bg-white px-4 py-2 text-base text-navy"
                  />
                </div>
              </>
            ) : null}
            <button
              type="button"
              onClick={saveByokSettings}
              className="min-h-touch rounded-full bg-navy px-5 font-semibold text-white"
            >
              {t.byokSave}
            </button>
            {byokSaved ? (
              <button
                type="button"
                onClick={clearByok}
                className="min-h-touch rounded-full border border-navy bg-paper px-5 font-semibold text-navy"
              >
                {t.byokClear}
              </button>
            ) : null}
          </div>
        </details>

        <nav aria-label={t.servicesLabel} className="mt-4 flex flex-wrap gap-2">
          {t.shortcuts.map((shortcut, i) => {
            const Icon = SHORTCUT_ICONS[i];
            return (
              <button
                key={shortcut.label}
                type="button"
                disabled={busy}
                onClick={() => void send(shortcut.prompt)}
                className="flex min-h-touch items-center gap-2 rounded-full border border-navy bg-paper px-4 font-semibold text-navy disabled:opacity-50"
              >
                <Icon aria-hidden="true" size={20} />
                {shortcut.label}
              </button>
            );
          })}
        </nav>

        <div aria-live="polite" aria-atomic="true" className="sr-only">
          {announcement}
        </div>
        <section
          role="log"
          aria-live="off"
          aria-label={t.conversationLabel}
          className="mt-4 flex min-h-[340px] flex-col gap-3 rounded-2xl border border-line bg-paper p-4"
        >
          {bubbles.slice(-100).map((bubble) => (
            <div
              key={bubble.id}
              lang={bubble.lang}
              className={`max-w-[92%] whitespace-pre-wrap [overflow-wrap:anywhere] rounded-2xl px-4 py-3 leading-relaxed sm:max-w-[88%] ${
                bubble.role === 'user'
                  ? 'self-end rounded-br-md bg-navy text-white'
                  : 'self-start rounded-bl-md border border-line bg-[#f1ead6]'
              }`}
            >
              <span className="sr-only">
                {bubble.role === 'user' ? t.youLabel : t.assistantLabel}:{' '}
              </span>
              {bubble.content}
            </div>
          ))}
          <div ref={endRef} />
        </section>
      </main>

      <div className="fixed inset-x-0 bottom-0 border-t border-line bg-ivory/95">
        <div className="mx-auto max-w-3xl px-4 py-3 pb-[max(0.75rem,env(safe-area-inset-bottom))]">
          <div className="flex items-end gap-2">
            <button
              type="button"
              aria-label={listening ? t.micStopLabel : t.micLabel}
              aria-pressed={listening}
              onClick={toggleMic}
              className={`flex h-[52px] w-[52px] shrink-0 items-center justify-center rounded-full border ${
                listening
                  ? 'border-gold bg-gold text-[#201a05]'
                  : 'border-navy bg-paper text-navy'
              }`}
            >
              <Mic aria-hidden="true" size={24} />
            </button>
            <label htmlFor="citizen-input" className="sr-only">
              {t.yourQuestion}
            </label>
            <textarea
              id="citizen-input"
              ref={inputRef}
              value={input}
              maxLength={MAX_CHARS}
              rows={2}
              placeholder={t.placeholder}
              onChange={(e) => setInput(e.target.value)}
              onKeyDown={(e) => {
                if (e.key === 'Enter' && !e.shiftKey && !e.nativeEvent.isComposing) {
                  e.preventDefault();
                  void send();
                }
              }}
              className="max-h-[130px] min-h-[52px] min-w-0 flex-1 resize-none overflow-y-auto rounded-2xl border border-[#b9ad8d] bg-white px-4 py-3 text-base text-navy"
            />
            {busy ? (
              <button
                type="button"
                onClick={() => abortRef.current?.abort()}
                className="flex h-[52px] shrink-0 items-center gap-2 rounded-full border border-navy bg-paper px-5 font-semibold text-navy"
              >
                <Square aria-hidden="true" size={18} />
                {t.stop}
              </button>
            ) : (
              <button
                type="button"
                onClick={() => void send()}
                className="flex h-[52px] shrink-0 items-center gap-2 rounded-full bg-navy px-5 font-semibold text-white"
              >
                <Send aria-hidden="true" size={20} />
                {t.send}
              </button>
            )}
          </div>
          <div className="mt-1 flex min-h-[22px] flex-wrap items-center gap-3">
            <p role="status" aria-live="polite" className="text-sm text-muted">
              {status}
            </p>
            {lastFailed && !busy ? (
              <button
                type="button"
                onClick={() => void send(lastFailed)}
                className="min-h-touch rounded-full border border-navy bg-paper px-4 font-semibold text-navy"
              >
                {t.retry}
              </button>
            ) : null}
          </div>
        </div>
      </div>
    </div>
  );
}
