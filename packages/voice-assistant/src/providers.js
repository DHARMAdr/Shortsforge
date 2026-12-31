// Browser providers. They need a real browser (microphone, Web Audio, speechSynthesis), so tests use fakes instead.
import { Segmenter, rms, smooth, wavFromFrames, looksLikeAssistant } from './audio.js';

// ONE microphone, opened once, cut into sentences with the Segmenter. Each sentence is sent to `transcribe(wavArrayBuffer)`
// (for ShortsForge that is POST /api/voice -> Whisper on the PC). Works without internet and in WebView2.
export class PcmListener {
  constructor({ transcribe, speakerState = () => ({ speaking: false }), recentAnswers = () => [] }) {
    this.transcribe = transcribe; this.speakerState = speakerState; this.recentAnswers = recentAnswers;
    this.stream = null; this.ctx = null; this.node = null; this.seg = null; this.level = 0;
  }
  async start({ onText, onError, onLevel }) {
    if (!navigator.mediaDevices || !window.AudioContext) throw new Error('This browser cannot use the microphone here.');
    try { this.stream = await navigator.mediaDevices.getUserMedia({ audio: { channelCount: 1, echoCancellation: true, noiseSuppression: true, autoGainControl: true } }); }
    catch (e) { throw new Error(e.name === 'NotFoundError' ? 'No microphone was found.' : 'Microphone blocked. Allow it in the browser and in Windows Privacy settings.'); }
    this.ctx = new AudioContext(); this.ctx.resume().catch(() => {});
    const rate = this.ctx.sampleRate, factor = rate % 16000 === 0 ? rate / 16000 : 1, outRate = rate / factor;
    const src = this.ctx.createMediaStreamSource(this.stream);
    this.node = this.ctx.createScriptProcessor(2048, 1, 1);
    const mute = this.ctx.createGain(); mute.gain.value = 0;                 // so you never hear yourself
    src.connect(this.node); this.node.connect(mute); mute.connect(this.ctx.destination);
    this.seg = new Segmenter({ frameSeconds: 2048 / rate });
    this.node.onaudioprocess = ev => {
      const raw = new Float32Array(ev.inputBuffer.getChannelData(0));
      let peak = 0; for (const x of raw) peak = Math.max(peak, Math.abs(x));
      const level = rms(raw); this.level = smooth(this.level, Math.min(1, level * 3.5)); onLevel && onLevel(this.level);
      this.seg.setSpeaking(!!this.speakerState().speaking);
      const small = factor > 1 ? raw.filter((_, i) => i % factor === 0) : raw;
      for (const e of this.seg.push(small, level, peak)) {
        if (e.type === 'barge' && this.onBarge) this.onBarge();
        if (e.type !== 'sentence') continue;
        Promise.resolve(this.transcribe(wavFromFrames(e.frames, outRate))).then(text => {
          text = String(text || '').trim();
          if (!text) return;
          if (e.near && this.recentAnswers().some(a => looksLikeAssistant(text, a, true))) return;   // its own voice
          onText(text);
        }).catch(err => onError(err));
      }
    };
  }
  async stop() {
    try { if (this.node) { this.node.onaudioprocess = null; this.node.disconnect(); } } catch (e) { /* closed */ }
    if (this.stream) this.stream.getTracks().forEach(t => t.stop());       // never leave the microphone open (plan section 8)
    if (this.ctx) await this.ctx.close().catch(() => {});
    this.stream = this.ctx = this.node = null; this.level = 0;
  }
}

// Browser text-to-speech behind the SpeechOutputProvider interface.
export class BrowserSpeaker {
  constructor() { this.speaking = false; this.onStart = null; this.onEnd = null; }
  speak(text, { language = 'en-IN', signal } = {}) {
    return new Promise(resolve => {
      if (!window.speechSynthesis) return resolve();
      speechSynthesis.cancel();
      const u = new SpeechSynthesisUtterance(text); u.lang = language;
      u.onstart = () => { this.speaking = true; this.onStart && this.onStart(); };
      u.onend = u.onerror = () => { this.speaking = false; this.onEnd && this.onEnd(); resolve(); };
      if (signal) signal.addEventListener('abort', () => speechSynthesis.cancel());
      speechSynthesis.speak(u);
    });
  }
  async stop() { if (window.speechSynthesis) speechSynthesis.cancel(); this.speaking = false; }
}
