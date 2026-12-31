# @shortsforge/voice-assistant

A reusable voice assistant button and engine, built from `Reusable_Voice_Assistant_Button_Plan.md`.
Plain JavaScript (no framework). Types for TypeScript users are in `src/index.d.ts`.

## The four layers (plan section 4)
| Layer | File | Job |
|---|---|---|
| A. UI | `src/ui.js`, `src/voice-assistant.css` | Draws the button, shows state, forwards clicks. Never opens a microphone. |
| B. Controller | `src/controller.js`, `src/states.js` | Owns the ONE state machine, sessions, cancel and cleanup. |
| C. Providers | `src/providers.js`, `src/audio.js` | Microphone -> sentences (voice detector), speech output. Swappable. |
| D. Host adapter | `adapters/shortsforge-adapter.js` | The only place that knows the app. Turns text into an answer. |

## Use it
```js
import { VoiceAssistantController, PcmListener, BrowserSpeaker, createVoiceButton } from './src/index.js';
import { shortsforgeAdapter, whisperTranscribe } from './adapters/shortsforge-adapter.js';
const speaker = new BrowserSpeaker();
const listener = new PcmListener({ transcribe: whisperTranscribe({ token }), speakerState: () => speaker });
const controller = new VoiceAssistantController({ listener, speaker, adapter: shortsforgeAdapter({ token }) });
createVoiceButton(controller);          // plus <link rel="stylesheet" href="src/voice-assistant.css">
```
For another app, write a new adapter (`handleCommand(command, signal) -> {text}`) and a `transcribe(wav)` function.

## What is built in
* States: off, requesting_permission, listening, processing, speaking, interrupted, error. Invalid moves are ignored.
* One microphone, opened once, cut into sentences with 0.5 s of pre-roll (first word is kept).
* Silence, clicks and noise are never sent to the speech engine.
* Half-duplex: the assistant's own voice is not heard as a command; a clearly louder voice interrupts it (barge-in).
* Echo guard: text that looks like the assistant's last answers is dropped right after it spoke.
* Old sessions cannot update the UI (session counter + AbortController).
* Real microphone level drives the rings/bars (`--lvl`). `prefers-reduced-motion` respected. Hit area 44 px or more.

## Tests
`node --test packages/voice-assistant/tests/*.test.js` (state machine, voice detector, half-duplex, echo guard, controller with fake providers).

## Honest limits / how to improve
* The ShortsForge app (`shortsforge/app/static/voice.js`) contains the same algorithm inline and does not import this package yet.
  Next step: serve `packages/voice-assistant/src` as static files and replace the inline code with the imports above.
* Output level is a visual only (browser speech has no readable audio); a real TTS stream could be analysed with Web Audio.
* No wake word yet. No settings panel in the package (language, noise) yet.
