export type Lang = 'en' | 'hi';

export interface UiStrings {
  tagline: string;
  demoStrong: string;
  demoRest: string;
  languageLabel: string;
  voiceReply: string;
  on: string;
  off: string;
  stopVoice: string;
  newChat: string;
  servicesLabel: string;
  conversationLabel: string;
  youLabel: string;
  assistantLabel: string;
  yourQuestion: string;
  placeholder: string;
  send: string;
  stop: string;
  micLabel: string;
  micStopLabel: string;
  hello: string;
  thinking: string;
  error: string;
  limit: string;
  empty: string;
  tooLong: string;
  micUnsupported: string;
  micDenied: string;
  micFailed: string;
  listening: string;
  heard: string;
  cancelled: string;
  retry: string;
  offline: string;
  timeout: string;
  done: string;
  skipToChat: string;
  languageChanged: string;
  byokTitle: string;
  byokWarning: string;
  byokProviderLabel: string;
  byokLabel: string;
  byokPlaceholder: string;
  byokSave: string;
  byokClear: string;
  byokSaved: string;
  byokNone: string;
  byokInvalid: string;
  byokRemoved: string;
  byokBaseUrlLabel: string;
  byokModelLabel: string;
  byokKeyOptional: string;
  byokEndpointNote: string;
  shortcuts: { label: string; prompt: string }[];
}

export const STRINGS: Record<Lang, UiStrings> = {
  en: {
    tagline: 'Boliye, Seva Sunegi',
    demoStrong: 'Demo only.',
    demoRest:
      'This is not an official government service. Never share a real Aadhaar number, OTP, PIN or bank detail here.',
    languageLabel: 'Language / भाषा',
    voiceReply: 'Voice reply',
    on: 'On',
    off: 'Off',
    stopVoice: 'Stop voice',
    newChat: 'New chat',
    servicesLabel: 'Citizen services',
    conversationLabel: 'Conversation',
    youLabel: 'You',
    assistantLabel: 'SevaSarthi',
    yourQuestion: 'Your question',
    placeholder: 'Type your question…',
    send: 'Send',
    stop: 'Stop',
    micLabel: 'Speak your question',
    micStopLabel: 'Stop listening',
    hello:
      'Namaste. I am SevaSarthi. Ask me about application status, appointments, documents, complaints or common citizen services.',
    thinking: 'SevaSarthi is thinking…',
    error: 'Sorry, I could not connect. Please check your internet and try again.',
    limit: 'Please wait a little before sending more messages.',
    empty: 'Please type or speak your question first.',
    tooLong: 'That message is too long. Please shorten it.',
    micUnsupported: 'Voice typing is not supported in this browser. Please type your question.',
    micDenied: 'Microphone permission was not given. Please type your question.',
    micFailed: 'I could not hear that clearly. Please try again or type your question.',
    listening: 'Listening… speak now. You can edit the text before sending.',
    heard: 'Heard you. Check the text, then press Send.',
    cancelled: 'Stopped.',
    retry: 'Try again',
    offline: 'You are offline. Please check your internet connection.',
    timeout: 'This is taking too long. The server may be waking up. Please try again.',
    done: 'Answer ready.',
    skipToChat: 'Skip to chat',
    languageChanged: 'Language changed. Your conversation is kept.',
    byokTitle: 'Use your own API key (optional)',
    byokWarning:
      'Your key stays in this browser and is sent only with your chat request, so the server can call the AI provider for you. The same applies to a custom endpoint and model. It is not saved on the server. Usage is billed to your provider account — use a limited key with a spending cap, never share it, and clear it on a shared device.',
    byokProviderLabel: 'AI provider',
    byokLabel: 'Your API key',
    byokPlaceholder: 'Paste your key…',
    byokSave: 'Save key',
    byokClear: 'Clear key',
    byokSaved: 'Saved in this browser:',
    byokNone: 'No key saved — the server key is used.',
    byokInvalid:
      'That does not look right. Please check the provider, key, endpoint and model and try again. A custom endpoint must be a public https address.',
    byokRemoved: 'Your key was removed from this browser.',
    byokBaseUrlLabel: 'Endpoint base URL',
    byokModelLabel: 'Model (optional)',
    byokKeyOptional: 'API key (optional for this provider)',
    byokEndpointNote:
      'The endpoint must be a public https address that our server can reach. An address on your own computer (localhost) will not work from here — expose it through a public https tunnel or gateway first. Endpoint and model also stay in this browser.',
    shortcuts: [
      { label: 'Application status', prompt: 'I want to check my application status.' },
      { label: 'Appointment', prompt: 'I want to book an appointment.' },
      { label: 'Documents', prompt: 'Which documents do I need?' },
      { label: 'Complaint', prompt: 'I want to register a complaint.' },
      { label: 'Common questions', prompt: 'What common citizen services can you help with?' },
    ],
  },
  hi: {
    tagline: 'Boliye, Seva Sunegi',
    demoStrong: 'केवल डेमो।',
    demoRest:
      'यह कोई आधिकारिक सरकारी सेवा नहीं है। यहाँ असली आधार नंबर, OTP, PIN या बैंक की जानकारी कभी न दें।',
    languageLabel: 'भाषा / Language',
    voiceReply: 'आवाज़ में जवाब',
    on: 'चालू',
    off: 'बंद',
    stopVoice: 'आवाज़ रोकें',
    newChat: 'नई बातचीत',
    servicesLabel: 'नागरिक सेवाएँ',
    conversationLabel: 'बातचीत',
    youLabel: 'आप',
    assistantLabel: 'सेवासारथी',
    yourQuestion: 'आपका सवाल',
    placeholder: 'अपना सवाल लिखिए…',
    send: 'भेजें',
    stop: 'रोकें',
    micLabel: 'बोलकर सवाल पूछिए',
    micStopLabel: 'सुनना रोकें',
    hello:
      'नमस्ते। मैं सेवासारथी हूँ। अर्जी की स्थिति, अपॉइंटमेंट, दस्तावेज़, शिकायत या आम नागरिक सेवाओं के बारे में पूछिए।',
    thinking: 'सेवासारथी सोच रहा है…',
    error: 'माफ़ कीजिए, संपर्क नहीं हो सका। कृपया इंटरनेट जाँचकर फिर कोशिश कीजिए।',
    limit: 'कृपया कुछ देर रुककर फिर संदेश भेजिए।',
    empty: 'कृपया पहले अपना सवाल लिखिए या बोलिए।',
    tooLong: 'संदेश बहुत लंबा है। कृपया छोटा करके भेजिए।',
    micUnsupported: 'इस ब्राउज़र में आवाज़ से लिखना उपलब्ध नहीं है। कृपया सवाल लिखिए।',
    micDenied: 'माइक की अनुमति नहीं मिली। कृपया सवाल लिखिए।',
    micFailed: 'आवाज़ साफ़ नहीं सुनाई दी। कृपया फिर कोशिश कीजिए या सवाल लिखिए।',
    listening: 'सुन रहा हूँ… अब बोलिए। भेजने से पहले लिखा हुआ बदल सकते हैं।',
    heard: 'सुन लिया। लिखा हुआ जाँचकर भेजें दबाइए।',
    cancelled: 'रोक दिया गया।',
    retry: 'फिर कोशिश करें',
    offline: 'आप ऑफ़लाइन हैं। कृपया इंटरनेट जाँचिए।',
    timeout: 'बहुत समय लग रहा है। सर्वर जाग रहा होगा। कृपया फिर कोशिश कीजिए।',
    done: 'जवाब तैयार है।',
    skipToChat: 'बातचीत पर जाएँ',
    languageChanged: 'भाषा बदल गई। आपकी बातचीत सुरक्षित है।',
    byokTitle: 'अपनी API key इस्तेमाल करें (वैकल्पिक)',
    byokWarning:
      'आपकी key इसी ब्राउज़र में रहती है और केवल आपके चैट अनुरोध के साथ भेजी जाती है, ताकि सर्वर आपकी ओर से AI provider को कॉल कर सके। यह सर्वर पर सेव नहीं होती। खर्च आपके provider खाते से कटेगा — सीमित key रखें, खर्च की सीमा लगाएँ, key किसी को न दें, और साझा डिवाइस पर इसे हटा दें।',
    byokProviderLabel: 'AI provider चुनिए',
    byokLabel: 'आपकी API key',
    byokPlaceholder: 'अपनी key यहाँ डालिए…',
    byokSave: 'key सेव करें',
    byokClear: 'key हटाएँ',
    byokSaved: 'इस ब्राउज़र में सेव है:',
    byokNone: 'कोई key सेव नहीं है — सर्वर की key इस्तेमाल होगी।',
    byokInvalid:
      'यह सही नहीं लग रहा। कृपया provider, key, endpoint और model जाँचकर फिर कोशिश कीजिए। Custom endpoint सार्वजनिक https पता होना चाहिए।',
    byokRemoved: 'आपकी key इस ब्राउज़र से हटा दी गई।',
    byokBaseUrlLabel: 'Endpoint base URL',
    byokModelLabel: 'Model (वैकल्पिक)',
    byokKeyOptional: 'API key (इस provider के लिए वैकल्पिक)',
    byokEndpointNote:
      'Endpoint ऐसा सार्वजनिक https पता होना चाहिए जहाँ हमारा सर्वर पहुँच सके। आपके अपने computer का पता (localhost) यहाँ से काम नहीं करेगा — पहले उसे किसी सार्वजनिक https tunnel या gateway से उपलब्ध कराइए। Endpoint और model भी इसी ब्राउज़र में रहते हैं।',
    shortcuts: [
      { label: 'अर्जी की स्थिति', prompt: 'मुझे अपनी अर्जी की स्थिति जाननी है।' },
      { label: 'अपॉइंटमेंट', prompt: 'मुझे अपॉइंटमेंट बुक करना है।' },
      { label: 'दस्तावेज़', prompt: 'मुझे कौन से दस्तावेज़ चाहिए?' },
      { label: 'शिकायत', prompt: 'मुझे शिकायत दर्ज करनी है।' },
      { label: 'आम सवाल', prompt: 'आप किन आम नागरिक सेवाओं में मदद कर सकते हैं?' },
    ],
  },
};

export const SPEECH_LANG: Record<Lang, string> = { en: 'en-IN', hi: 'hi-IN' };
