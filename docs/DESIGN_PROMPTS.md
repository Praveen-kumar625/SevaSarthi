# SevaSarthi Design Prompt Pack

Ready prompts for Google Stitch, Figma (AI/first draft) and v0.
Purpose: design variants only. The shipped citizen page is the
hand-written app in `frontend-app/`; never paste generated code over it
without review, and never let a design tool invent government data,
fees, statuses or integrations.

Shared design language (paste at the top of every prompt):

```text
Product: SevaSarthi, a Hindi-English citizen services assistant for India.
Tagline: "Boliye, Seva Sunegi".
Look: warm ivory background #f7f1e3, deep navy #10243e header and text,
gold #c9a227 accents and rules, paper-white cards #fffdf7.
Type: Hind / Noto Sans Devanagari / Poppins, large readable sizes,
line-height at least 1.6, full Devanagari support.
Feel: trustworthy, calm, simple, human. Like a helpful government help
desk, not a flashy AI startup. No gradients, no neon, no glow, no
generic dashboard cards, no stock-photo people.
Rules: every button at least 48px tall, one clear main action, plain
words a first-time smartphone user understands, visible demo disclaimer,
never ask for Aadhaar number, OTP, PIN or bank details.
```

## 1. Citizen chat page, mobile (Stitch / Figma)

```text
[shared design language]
Design a mobile-first chat page, 390x844.
Top: navy header with "SevaSarthi" in large ivory letters and the gold
tagline "Boliye, Seva Sunegi" under it.
Below the header: a soft yellow notice strip: "Demo only. This is not an
official government service. Never share a real Aadhaar number, OTP, PIN
or bank detail here."
Then a language toggle: two big pill buttons "English" and "हिन्दी", the
selected one filled gold.
Then five service shortcut pills with simple line icons: Application
status, Appointment, Documents, Complaint, Common questions.
Main area: chat conversation on a paper-white rounded panel. Assistant
messages left in soft cream bubbles, citizen messages right in navy
bubbles with white text. First assistant message: "Namaste. I am
SevaSarthi. Ask me about application status, appointments, documents,
complaints or common citizen services."
Bottom, fixed: a round gold microphone button, a large rounded text box
"Type your question…", and a navy "Send" button. Small status line under
the composer.
Show three states as separate frames: empty greeting, listening
(microphone highlighted, "Listening… speak now"), and assistant thinking.
```

## 2. Citizen chat page, desktop (Stitch / Figma)

```text
[shared design language]
Same citizen chat page as the mobile design, adapted for desktop
1440x900. Content column centred, maximum width about 800px, generous
ivory margins. Header, demo notice, language toggle, voice-reply toggle,
stop-voice and new-chat buttons in one calm toolbar row. Five service
shortcuts in one row. Chat panel taller, composer fixed to the bottom of
the column, not the full window width. Nothing else on the page: no
sidebar, no marketing sections, no footer links.
```

## 3. Hindi version (Stitch / Figma)

```text
[shared design language]
The same mobile citizen chat page, fully in Hindi (Devanagari):
header "SevaSarthi", tagline "Boliye, Seva Sunegi", language toggle with
"हिन्दी" selected gold and "English" unselected.
Notice: "केवल डेमो। यह कोई आधिकारिक सरकारी सेवा नहीं है। यहाँ असली आधार
नंबर, OTP, PIN या बैंक की जानकारी कभी न दें।"
Shortcuts: अर्जी की स्थिति, अपॉइंटमेंट, दस्तावेज़, शिकायत, आम सवाल.
First assistant message: "नमस्ते। मैं सेवासारथी हूँ। अर्जी की स्थिति,
अपॉइंटमेंट, दस्तावेज़, शिकायत या आम नागरिक सेवाओं के बारे में पूछिए।"
Composer placeholder: "अपना सवाल लिखिए…", send button "भेजें",
voice reply toggle "आवाज़ में जवाब: बंद", new chat "नई बातचीत".
Check that Devanagari matras are never clipped by line-height.
```

## 4. Voice states (Stitch / Figma)

```text
[shared design language]
Four mobile frames of the SevaSarthi chat page showing voice behaviour:
1. Idle: microphone button navy outline, placeholder "Type your question…".
2. Listening: microphone filled gold with a soft pulse ring, status text
   "Listening… speak now. You can edit the text before sending.", partial
   Hindi transcript visible inside the text box.
3. Heard, ready to send: transcript complete in the text box, status
   "Heard you. Check the text, then press Send.", Send button prominent.
4. Speaking reply: voice-reply toggle on (gold), a "Stop voice" button
   visible, assistant bubble complete.
Also one error frame: microphone denied, friendly status text "Microphone
permission was not given. Please type your question.", text box focused.
No waveform decoration, no robot imagery.
```

## 5. v0 variant prompt (throwaway exploration only)

```text
Build a single-page React + Tailwind citizen chat UI called SevaSarthi.
Ivory #f7f1e3 background, navy #10243e header, gold #c9a227 accents,
Hind/Noto Sans Devanagari font stack. Header with title and tagline
"Boliye, Seva Sunegi". Demo disclaimer strip. English/हिन्दी toggle that
switches every UI string. Five service shortcut pills with Lucide icons:
Application status, Appointment, Documents, Complaint, Common questions.
Chat bubbles, assistant left cream, user right navy. Fixed bottom
composer with microphone button, textarea and Send button, all targets
at least 48px. Mobile-first, max content width 800px, aria labels on
every control, aria-live on the conversation. No backend calls, no fake
government data, no gradients or neon.
```

## 6. What to reject from any generated design

- Fake application statuses, fees, dates, office names or citizen data.
- Government emblems, flags or "official" wording. SevaSarthi is a demo.
- Any field asking for Aadhaar, OTP, PIN, password or bank details.
- Small tap targets, low-contrast grey text, clipped Devanagari.
- Marketing hero sections, sidebars, dashboards or extra navigation.
- English-only strings, or Hindi shown as decoration instead of full UI.
