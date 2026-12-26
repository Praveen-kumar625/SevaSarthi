// Thin wrappers over the browser Web Speech API.
// Support varies by browser (best in Chrome/Edge); every caller must
// keep the text path working when these return "unsupported".

interface SpeechRecognitionResultLike {
  0: { transcript: string };
}
interface SpeechRecognitionEventLike {
  results: ArrayLike<SpeechRecognitionResultLike>;
}
interface SpeechRecognitionErrorLike {
  error: string;
}
export interface SpeechRecognitionLike {
  lang: string;
  interimResults: boolean;
  continuous: boolean;
  onstart: (() => void) | null;
  onresult: ((event: SpeechRecognitionEventLike) => void) | null;
  onerror: ((event: SpeechRecognitionErrorLike) => void) | null;
  onend: (() => void) | null;
  start: () => void;
  stop: () => void;
}
type SpeechRecognitionCtor = new () => SpeechRecognitionLike;

export function getSpeechRecognition(): SpeechRecognitionCtor | null {
  const w = window as unknown as {
    SpeechRecognition?: SpeechRecognitionCtor;
    webkitSpeechRecognition?: SpeechRecognitionCtor;
  };
  return w.SpeechRecognition || w.webkitSpeechRecognition || null;
}

// Strip markdown/URLs so the spoken reply sounds like a person,
// and split long answers into sentences (some browsers cut off
// one very long utterance).
export function cleanForSpeech(text: string): string[] {
  const cleaned = text
    .replace(/https?:\/\/\S+/g, '')
    .replace(/[*_#>`~|]/g, '')
    .replace(/\s+/g, ' ')
    .trim();
  if (!cleaned) return [];
  const parts = cleaned.match(/[^.!?।]+[.!?।]?/g) || [cleaned];
  // A sentence with no punctuation can still be very long; some
  // browsers cut off one huge utterance, so cap each chunk at a
  // word boundary as well.
  const chunks: string[] = [];
  for (const part of parts) {
    let rest = part.trim();
    while (rest.length > 180) {
      const cut = rest.lastIndexOf(' ', 180);
      const at = cut > 60 ? cut : 180;
      chunks.push(rest.slice(0, at).trim());
      rest = rest.slice(at).trim();
    }
    if (rest) chunks.push(rest);
  }
  return chunks;
}

export function speak(text: string, lang: string): boolean {
  if (!('speechSynthesis' in window)) return false;
  const chunks = cleanForSpeech(text);
  if (!chunks.length) return false;
  window.speechSynthesis.cancel();
  const pickVoice = () =>
    window.speechSynthesis
      .getVoices()
      .find((v) => v.lang.toLowerCase().startsWith(lang.slice(0, 2)));
  const enqueue = () => {
    const voice = pickVoice();
    for (const chunk of chunks) {
      const utterance = new SpeechSynthesisUtterance(chunk);
      utterance.lang = lang;
      if (voice) utterance.voice = voice;
      window.speechSynthesis.speak(utterance);
    }
  };
  // Voices often load asynchronously; wait once if none are ready.
  if (window.speechSynthesis.getVoices().length === 0) {
    let done = false;
    const once = () => {
      if (done) return;
      done = true;
      enqueue();
    };
    window.speechSynthesis.addEventListener('voiceschanged', once, { once: true });
    setTimeout(once, 600);
  } else {
    enqueue();
  }
  return true;
}

export function stopSpeaking(): void {
  if ('speechSynthesis' in window) window.speechSynthesis.cancel();
}
