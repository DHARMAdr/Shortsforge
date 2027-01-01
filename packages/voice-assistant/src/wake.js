// Wake word ("Hey Forge") - pure logic, no browser needed, so `node --test` can check it.
// WHY: with the mic always ON, a TV or a chat next to you could run commands. With the wake word ON, Forge only
//      reacts after you say "Hey Forge" (then it stays "awake" for a few seconds, so you can give several commands).
// HOW: Wake.process(text) looks at ONE finished sentence and answers:
//        {act:'ignore'}              - not for Forge (no wake word and not awake) -> do nothing
//        {act:'wake'}                - only the wake phrase was said ("hey forge") -> show/say "Yes?" and wait
//        {act:'run', text:'...'}     - a command (the wake phrase, if any, is cut off the front)
//      Speech recognisers write the name in many ways ("for ge", "forage", "4 ge"), so we accept near spellings.
// TO IMPROVE: let the user choose their own wake phrase in Settings; use a tiny keyword-spotting model instead of
//             reading the text.

// The names Whisper/Chrome often produce for "forge".
const NAMES = ['forge', 'forged', 'forges', 'forage', 'forg', 'for ge', 'fourge', '4ge', 'foreg', 'forj', 'porge', 'orge'];
const GREETS = ['hey', 'hi', 'hello', 'ok', 'okay', 'hay', 'a', 'yo', 'oh'];

const clean = t => String(t || '').toLowerCase().replace(/[^a-z0-9\u0900-\u097f\s]/g, ' ').replace(/\s+/g, ' ').trim();

// If the sentence STARTS with "<greeting> <name>", return the words after it, else null.
// The greeting is optional only when the name is clearly alone in the first position ("forge, zoom in").
export function stripWake(text) {
  const t = clean(text);
  if (!t) return null;
  const nameRx = NAMES.map(n => n.replace(/ /g, '\\s?')).join('|');
  const greetRx = GREETS.join('|');
  const withGreet = new RegExp('^(?:(?:' + greetRx + ')\\s+)(?:' + nameRx + ')\\b\\s*(.*)$');
  let m = t.match(withGreet);
  if (m) return m[1].trim();
  const bare = new RegExp('^(?:' + nameRx + ')\\b\\s*(.*)$');          // "forge go to clips"
  m = t.match(bare);
  if (m) return m[1].trim();
  return null;
}

export class Wake {
  // awakeMs = how long Forge stays awake after the wake phrase or after a command.
  constructor({ enabled = false, awakeMs = 12000, now = () => Date.now() } = {}) {
    this.enabled = enabled; this.awakeMs = awakeMs; this.now = now; this.until = 0;
  }
  setEnabled(on) { this.enabled = !!on; if (!on) this.until = 0; }
  awake() { return !this.enabled || this.now() < this.until; }
  sleep() { this.until = 0; }
  process(text) {
    const words = String(text || '').trim();
    if (!this.enabled) return { act: 'run', text: words };             // wake word OFF: everything runs as before
    const rest = stripWake(words);
    if (rest !== null) {
      this.until = this.now() + this.awakeMs;
      return rest ? { act: 'run', text: rest } : { act: 'wake' };
    }
    if (this.now() < this.until) {                                      // awake: a normal command, stay awake a bit longer
      this.until = this.now() + this.awakeMs;
      return { act: 'run', text: words };
    }
    return { act: 'ignore' };
  }
}
