// VoiceStateMachine - the ONE place where the voice state changes.
// WHY: if the button, the microphone and the speaker each set the state themselves, they fight each other
//      (this was the cause of the "ugly square" and the stuck "listening" look in older versions).
// HOW: a table says which state may follow which. Anything else is ignored (and reported to `onInvalid`).
// TO IMPROVE: add a "paused" state for when the browser tab is hidden.

export const STATES = ['off', 'requesting_permission', 'listening', 'processing', 'speaking', 'interrupted', 'error'];

// The allowed moves, copied from section 7 of the plan.
export const TRANSITIONS = {
  off: ['requesting_permission', 'listening'],
  requesting_permission: ['listening', 'error', 'off'],
  listening: ['processing', 'off', 'error'],
  processing: ['speaking', 'listening', 'off', 'error'],
  speaking: ['listening', 'off', 'interrupted', 'error'],
  interrupted: ['listening', 'off'],
  error: ['off', 'requesting_permission'],
};

// Text for people (also read by screen readers) - colour is never the only signal.
export const LABELS = {
  off: 'Voice assistant off',
  requesting_permission: 'Allow microphone access',
  listening: 'Listening',
  processing: 'Understanding command',
  speaking: 'Assistant is speaking',
  interrupted: 'Response interrupted',
  error: 'Microphone or voice error',
};

export class VoiceStateMachine {
  constructor({ onChange = () => {}, onInvalid = () => {} } = {}) {
    this.state = 'off';
    this.onChange = onChange;
    this.onInvalid = onInvalid;
  }

  can(next) { return (TRANSITIONS[this.state] || []).includes(next); }

  // Returns true when the state really changed.
  go(next) {
    if (next === this.state) return false;
    if (!this.can(next)) { this.onInvalid(this.state, next); return false; }
    const previous = this.state;
    this.state = next;
    this.onChange(next, previous);
    return true;
  }

  // Turning everything off is always allowed (used by cleanup after errors).
  forceOff() {
    if (this.state === 'off') return;
    const previous = this.state;
    this.state = 'off';
    this.onChange('off', previous);
  }
}
