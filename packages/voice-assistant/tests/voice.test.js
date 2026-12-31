// Tests for the reusable voice package. Run: node --test packages/voice-assistant/tests/
import test from 'node:test';
import assert from 'node:assert/strict';
import { VoiceStateMachine, Segmenter, VoiceAssistantController, rms, wavFromFrames, looksLikeAssistant } from '../src/index.js';

test('state machine allows the plan moves and refuses others', () => {
  const bad = [];
  const m = new VoiceStateMachine({ onInvalid: (a, b) => bad.push(a + '>' + b) });
  assert.equal(m.go('listening'), true);
  assert.equal(m.go('speaking'), false);              // listening -> speaking is not allowed
  assert.equal(m.go('processing'), true);
  assert.equal(m.go('speaking'), true);
  assert.equal(m.go('interrupted'), true);
  assert.equal(m.go('listening'), true);
  assert.deepEqual(bad, ['listening>speaking']);
  m.forceOff(); assert.equal(m.state, 'off');
});

test('rms and wav header', () => {
  assert.equal(rms([]), 0);
  assert.ok(Math.abs(rms([0.5, -0.5, 0.5, -0.5]) - 0.5) < 1e-9);
  const wav = wavFromFrames([new Float32Array(1600)], 16000), v = new DataView(wav);
  assert.equal(String.fromCharCode(v.getUint8(0), v.getUint8(1), v.getUint8(2), v.getUint8(3)), 'RIFF');
  assert.equal(v.getUint32(24, true), 16000); assert.equal(wav.byteLength, 44 + 3200);
});

const feed = (seg, level, n, extra = {}) => { const out = []; for (let i = 0; i < n; i++) out.push(...seg.push(new Float32Array(4), level, level, extra)); return out; };

test('segmenter: a spoken sentence is cut out with pre-roll; silence and clicks are dropped', () => {
  const seg = new Segmenter({ frameSeconds: 0.04 });
  assert.equal(feed(seg, 0.002, 50).length, 0);                       // silence: nothing
  const ev = [...feed(seg, 0.2, 20), ...feed(seg, 0.001, 30)];         // 0.8 s of voice then quiet
  const s = ev.find(e => e.type === 'sentence');
  assert.ok(s, 'sentence expected');
  assert.ok(s.frames.length >= 20 + 5, 'pre-roll kept');
  const click = [...feed(seg, 0.2, 3), ...feed(seg, 0.001, 30)];       // 0.12 s click
  assert.ok(click.find(e => e.type === 'dropped'));
  assert.ok(!click.find(e => e.type === 'sentence'));
});

test('segmenter: half-duplex ignores the room while speaking; a loud voice interrupts', () => {
  let t = 0; const seg = new Segmenter({ frameSeconds: 0.04, now: () => t });
  seg.setSpeaking(true);
  assert.equal(feed(seg, 0.03, 40).length, 0);                         // quiet echo: ignored
  const ev = feed(seg, 0.3, 6);                                         // loud: barge-in
  assert.ok(ev.find(e => e.type === 'barge'));
  const rest = [...feed(seg, 0.3, 15), ...feed(seg, 0.001, 30)];
  assert.ok(rest.find(e => e.type === 'sentence'), 'the interrupting words are captured');
});

test('segmenter: waits after the assistant stops (cooldown)', () => {
  let t = 1000; const seg = new Segmenter({ frameSeconds: 0.04, now: () => t });
  seg.setSpeaking(true); t = 2000; seg.setSpeaking(false);
  assert.equal(seg.cooling(), true);
  assert.equal(feed(seg, 0.2, 10).length, 0);                           // tail of the assistant voice: ignored
  t = 3000; assert.equal(seg.cooling(), false);
});

test('echo guard', () => {
  assert.equal(looksLikeAssistant('opened the editor tab', 'Opened the editor tab.'), true);
  assert.equal(looksLikeAssistant('zoom in', 'Opened the editor tab.'), false);
  assert.equal(looksLikeAssistant('go to the editor', 'Switched to the editor tab', true), true);
});

// ---- controller with fake providers ----
const fakes = () => {
  const log = []; let sendText = null;
  const listener = { async start(h) { sendText = h.onText; log.push('listen'); }, async stop() { log.push('unlisten'); } };
  const speaker = { async speak(t) { log.push('say:' + t); }, async stop() { log.push('hush'); } };
  const adapter = { async handleCommand(c) { log.push('cmd:' + c.text); return { text: 'ok ' + c.text }; } };
  return { log, listener, speaker, adapter, say: t => sendText(t) };
};

test('controller: listen -> process -> speak -> listen again (continuous)', async () => {
  const f = fakes(); const c = new VoiceAssistantController({ listener: f.listener, speaker: f.speaker, adapter: f.adapter });
  await c.start(); assert.equal(c.state, 'listening');
  await f.say('zoom in'); await new Promise(r => setTimeout(r, 10));
  assert.deepEqual(f.log, ['listen', 'cmd:zoom in', 'say:ok zoom in']);
  assert.equal(c.state, 'listening');
  await f.say('open settings'); await new Promise(r => setTimeout(r, 10));
  assert.ok(f.log.includes('cmd:open settings'));                       // the 2nd command works too
  await c.stop(); assert.equal(c.state, 'off'); assert.ok(f.log.includes('unlisten'));
});

test('controller: single-response mode returns to off; stale answers are ignored after stop', async () => {
  const f = fakes(); let release;
  f.adapter.handleCommand = () => new Promise(r => { release = () => r({ text: 'late' }); });
  const c = new VoiceAssistantController({ listener: f.listener, speaker: f.speaker, adapter: f.adapter, config: { continuousListening: false } });
  await c.start(); f.say('hello'); await new Promise(r => setTimeout(r, 5));
  assert.equal(c.state, 'processing');
  await c.stop(); release(); await new Promise(r => setTimeout(r, 10));
  assert.equal(c.state, 'off'); assert.ok(!f.log.some(x => x.startsWith('say:')));
});

test('controller: permission error ends in the error state and cleans up', async () => {
  const f = fakes(); f.listener.start = async () => { throw new Error('blocked'); };
  const c = new VoiceAssistantController({ listener: f.listener, speaker: f.speaker, adapter: f.adapter });
  await c.start(); assert.equal(c.state, 'error'); assert.equal(c.snapshot.error, 'blocked');
  await c.toggle(); assert.ok(['requesting_permission', 'error'].includes(c.state));   // retry only after a user click
});

test('controller: interrupt while speaking stops speech and listens', async () => {
  const f = fakes(); let finish;
  f.speaker.speak = t => new Promise(r => { f.log.push('say:' + t); finish = r; });
  const c = new VoiceAssistantController({ listener: f.listener, speaker: f.speaker, adapter: f.adapter });
  await c.start(); f.say('hi'); await new Promise(r => setTimeout(r, 10));
  assert.equal(c.state, 'speaking');
  await c.toggle();                                                      // click while speaking
  assert.equal(c.state, 'listening'); assert.ok(f.log.includes('hush'));
  finish();
});
