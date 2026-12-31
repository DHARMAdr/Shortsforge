// VoiceAssistantController - owns the state machine and joins: listener (input), speaker (output) and the host adapter.
// WHY: the plan (section 4) wants the voice engine independent of the button and of the app. The button only shows
//      the state and sends clicks; the host app only turns text into an answer.
// HOW: providers are plain objects you pass in (so tests can use fakes):
//   listener: { start({onText,onError,onLevel}) -> Promise, stop() }          // one finished sentence at a time
//   speaker:  { speak(text,{signal}) -> Promise (resolves when playback ENDS), stop(), onStart? }
//   adapter:  { handleCommand({text,language,isFinal,timestamp}, signal) -> Promise<{text,shouldSpeak?,resumeListening?}> }
// Every asynchronous job carries a session number; results of an OLD session are ignored (plan section 7).
import { VoiceStateMachine, LABELS } from './states.js';

export const DEFAULT_CONFIG = {
  language: 'en-IN', continuousListening: true, showTranscript: true, draggable: true,
  interruptOnButtonClick: true, autoSpeakResponses: true, maxCommandDurationMs: 30000, silenceTimeoutMs: 1000,
};

export class VoiceAssistantController {
  constructor({ listener, speaker, adapter, config = {} }) {
    this.listener = listener; this.speaker = speaker; this.adapter = adapter;
    this.config = { ...DEFAULT_CONFIG, ...config };
    this.session = 0; this.abort = null; this.listeners = new Set();
    this.snapshot = { state: 'off', transcript: '', audioLevel: 0, error: undefined };
    this.machine = new VoiceStateMachine({
      onChange: s => { this.snapshot = { ...this.snapshot, state: s, error: s === 'error' ? this.snapshot.error : undefined }; this.emit(); },
      onInvalid: (a, b) => this.config.debug && console.warn('[voice] ignored move', a, '->', b),
    });
  }
  get state() { return this.machine.state; }
  label() { return LABELS[this.state]; }
  subscribe(fn) { this.listeners.add(fn); fn(this.snapshot); return () => this.listeners.delete(fn); }
  emit() { this.listeners.forEach(fn => { try { fn(this.snapshot); } catch (e) { /* a bad subscriber must not break the engine */ } }); }
  setLevel(v) { this.snapshot = { ...this.snapshot, audioLevel: Math.max(0, Math.min(1, v)) }; this.emit(); }

  // Button click: first click starts, a click while speaking interrupts, a click while active turns OFF.
  async toggle() {
    if (this.state === 'off' || this.state === 'error') return this.start();
    if (this.state === 'speaking' && this.config.interruptOnButtonClick && this.config.continuousListening) return this.interrupt();
    return this.stop();
  }

  async start() {
    if (this.state !== 'off' && this.state !== 'error') return;      // never two sessions at once
    const id = ++this.session;
    this.machine.go('requesting_permission');
    try {
      await this.listener.start({
        onText: text => this.onText(id, text),
        onError: err => this.fail(id, err),
        onLevel: v => { if (id === this.session) this.setLevel(v); },
      });
    } catch (err) { return this.fail(id, err); }
    if (id !== this.session) return;                                 // switched off while the permission box was open
    this.machine.go('listening');
  }

  async onText(id, text) {
    if (id !== this.session || this.state !== 'listening') return;   // old session, or a sentence at the wrong time
    this.snapshot = { ...this.snapshot, transcript: text }; this.emit();
    this.machine.go('processing');
    this.abort = new AbortController();
    const signal = this.abort.signal;
    let reply;
    try { reply = await this.adapter.handleCommand({ text, language: this.config.language, isFinal: true, timestamp: Date.now() }, signal); }
    catch (err) { if (id === this.session && !signal.aborted) this.fail(id, err); return; }
    if (id !== this.session || signal.aborted) return;               // interrupted meanwhile: drop the stale answer
    if (!reply || !reply.text || reply.shouldSpeak === false || !this.config.autoSpeakResponses) return this.afterAnswer(id, reply);
    if (!this.machine.go('speaking')) return this.afterAnswer(id, reply);
    try { await this.speaker.speak(reply.text, { language: this.config.language, signal }); } catch (err) { /* stopped: fine */ }
    if (id === this.session && this.state === 'speaking') this.afterAnswer(id, reply);
  }

  afterAnswer(id, reply) {
    if (id !== this.session) return;
    const again = reply && reply.resumeListening !== undefined ? reply.resumeListening : this.config.continuousListening;
    this.machine.go(again ? 'listening' : 'off');
    if (!again) this.cleanup();
  }

  // Stop Forge talking, keep the microphone on (the user wants to say something).
  async interrupt() {
    if (this.state !== 'speaking') return;
    if (this.abort) this.abort.abort();
    try { await this.speaker.stop(); } catch (e) { /* already stopped */ }
    this.machine.go('interrupted');
    this.machine.go('listening');
  }

  async stop() {                                                      // turning OFF: cancel everything and free the microphone
    this.session++;
    if (this.abort) this.abort.abort();
    await this.cleanup();
    this.machine.forceOff();
  }
  async cleanup() {
    try { await this.speaker.stop(); } catch (e) { /* ignore */ }
    try { await this.listener.stop(); } catch (e) { /* ignore */ }
    this.snapshot = { ...this.snapshot, audioLevel: 0 }; this.emit();
  }
  async fail(id, err) {
    if (id !== this.session) return;
    this.snapshot = { ...this.snapshot, error: (err && err.message) || String(err) };
    this.machine.go('error');
    this.session++;
    await this.cleanup();
  }
}
