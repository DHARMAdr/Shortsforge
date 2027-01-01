// Small pure helpers for sound. No browser needed, so they are easy to test with `node --test`.

// Loudness of one piece of sound (RMS = root mean square), 0..1.
export function rms(samples) {
  if (!samples || !samples.length) return 0;
  let sum = 0;
  for (let i = 0; i < samples.length; i++) sum += samples[i] * samples[i];
  return Math.sqrt(sum / samples.length);
}

// Smooth a jumpy level so the animation does not flicker (plan section 9): new = old * 0.75 + current * 0.25
export function smooth(previous, current, keep = 0.75) { return previous * keep + current * (1 - keep); }

// Float32 pieces -> 16-bit WAV bytes (an ArrayBuffer). Whisper and ffmpeg both read this.
export function wavFromFrames(frames, rate) {
  let total = 0;
  for (const f of frames) total += f.length;
  const buffer = new ArrayBuffer(44 + total * 2);
  const view = new DataView(buffer);
  const text = (at, t) => { for (let i = 0; i < t.length; i++) view.setUint8(at + i, t.charCodeAt(i)); };
  text(0, 'RIFF'); view.setUint32(4, 36 + total * 2, true); text(8, 'WAVE'); text(12, 'fmt ');
  view.setUint32(16, 16, true); view.setUint16(20, 1, true); view.setUint16(22, 1, true);
  view.setUint32(24, rate, true); view.setUint32(28, rate * 2, true); view.setUint16(32, 2, true); view.setUint16(34, 16, true);
  text(36, 'data'); view.setUint32(40, total * 2, true);
  let at = 44;
  for (const f of frames) for (let i = 0; i < f.length; i++) {
    const x = Math.max(-1, Math.min(1, f[i]));
    view.setInt16(at, x < 0 ? x * 32768 : x * 32767, true); at += 2;
  }
  return buffer;
}

// Segmenter - cuts a stream of sound pieces into SENTENCES (this is the "voice detector").
//   * keeps `preRollSeconds` of sound from BEFORE the voice began, so the first word is not lost
//   * ignores pieces that are too short or too quiet (that is noise, not speech)
//   * half-duplex: while the assistant speaks (`setSpeaking(true)`) nothing is captured, unless a clearly LOUDER voice
//     (the user) goes on for a few pieces - that is a "barge-in"
// push(frame, level, peak) returns events: {type:'start'} | {type:'barge'} | {type:'sentence', frames, voiced, peak, near}
export class Segmenter {
  constructor({ frameSeconds = 0.04, preRollSeconds = 0.5, quietEnd = 1.0, maxSeconds = 30, minVoiced = 0.35,
                minPeak = 0.03, cooldownMs = 800, now = () => Date.now() } = {}) {
    Object.assign(this, { frameSeconds, quietEnd, maxSeconds, minVoiced, minPeak, cooldownMs, now });
    this.preMax = Math.ceil(preRollSeconds / frameSeconds);
    this.floor = 0.01; this.pre = []; this.cap = null; this.on = 0; this.barge = 0;
    this.speaking = false; this.endedAt = 0;
  }
  // What is being captured right now (for live partial text). null when no sentence is open.
  snapshot() { return this.cap ? { frames: this.cap.frames.slice(), voiced: this.cap.voiced * this.frameSeconds, near: this.cap.near } : null; }
  setSpeaking(value) { if (this.speaking && !value) this.endedAt = this.now(); this.speaking = value; }
  cooling() { return this.now() - this.endedAt < this.cooldownMs; }
  nearSpeech() { return this.speaking || this.now() - this.endedAt < 2500; }
  threshold() { return Math.max(0.015, this.floor * 3.5); }
  bargeThreshold() { return Math.max(0.05, this.floor * 8); }

  push(frame, level, peak = level) {
    const out = [];
    const busy = this.speaking || this.cooling();
    if (!this.cap && !busy) {                              // learn the room noise only while nothing is happening
      if (level < this.floor * 2.5 + 0.004) this.floor = this.floor * 0.95 + level * 0.05;
      else this.floor = Math.min(0.06, this.floor + 0.0003);
    }
    if (!(this.cap && this.cap.barged) && busy) {          // HALF-DUPLEX
      this.pre.push(frame); if (this.pre.length > this.preMax) this.pre.shift();
      this.cap = null;
      this.barge = this.speaking && level > this.bargeThreshold() ? this.barge + 1 : 0;
      if (this.barge >= 4 && this.speaking) {
        const got = this.pre.slice(-(this.barge + 9)); this.pre = [];
        this.cap = { near: true, frames: got, voiced: this.barge, peak, quiet: 0, barged: true };
        this.barge = 0; this.speaking = false; this.endedAt = 0;
        out.push({ type: 'barge' });
      }
      return out;
    }
    this.barge = 0;
    if (!this.cap) {
      this.pre.push(frame); if (this.pre.length > this.preMax) this.pre.shift();
      this.on = level > this.threshold() ? this.on + 1 : 0;
      if (this.on >= 3) {
        this.cap = { near: this.nearSpeech(), frames: this.pre.slice(), voiced: this.on, peak, quiet: 0 };
        this.pre = []; this.on = 0; out.push({ type: 'start' });
      }
      return out;
    }
    this.cap.frames.push(frame); this.cap.peak = Math.max(this.cap.peak, peak);
    if (level > this.threshold()) { this.cap.voiced++; this.cap.quiet = 0; } else this.cap.quiet += this.frameSeconds;
    if (this.cap.quiet >= this.quietEnd || this.cap.frames.length * this.frameSeconds > this.maxSeconds) {
      const c = this.cap; this.cap = null; this.pre = [];
      const voiced = c.voiced * this.frameSeconds;
      if (voiced >= this.minVoiced && c.peak >= this.minPeak) out.push({ type: 'sentence', frames: c.frames, voiced, peak: c.peak, near: c.near });
      else out.push({ type: 'dropped' });                  // too short / too quiet: not speech
    }
    return out;
  }
}

// Words in a text, lower case. Used by the echo guard.
export const words = t => String(t || '').toLowerCase().replace(/[^a-z0-9\u0900-\u097f\s]/g, ' ').split(/\s+/).filter(Boolean);

// Echo guard: does `heard` look like the assistant's own sentence? (right after it spoke, 50 % of the words is enough)
export function looksLikeAssistant(heard, spoken, strict = false) {
  const h = words(heard), s = new Set(words(spoken));
  if (!h.length || !s.size) return false;
  const share = h.filter(w => s.has(w)).length / h.length;
  return share >= 0.7 || (strict && h.length >= 3 && share >= 0.5);
}
