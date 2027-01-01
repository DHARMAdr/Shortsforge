// Tests for the wake word ("Hey Forge") and Segmenter.snapshot. Run: node --test packages/voice-assistant/tests/
import test from 'node:test';
import assert from 'node:assert/strict';
import { Wake, stripWake, Segmenter } from '../src/index.js';

test('stripWake cuts the wake phrase and accepts near spellings', () => {
  assert.equal(stripWake('Hey Forge, go to clips'), 'go to clips');
  assert.equal(stripWake('okay forge zoom in'), 'zoom in');
  assert.equal(stripWake('hey forage'), '');
  assert.equal(stripWake('hi for ge open settings'), 'open settings');
  assert.equal(stripWake('forge pause'), 'pause');
  assert.equal(stripWake('go to clips'), null);
  assert.equal(stripWake('I need to forge ahead'), null);   // the name in the MIDDLE is not a wake word
});

test('wake OFF: everything runs', () => {
  const w = new Wake({ enabled: false });
  assert.deepEqual(w.process('zoom in'), { act: 'run', text: 'zoom in' });
});

test('wake ON: ignore until called, then stay awake for a while', () => {
  let t = 1000; const w = new Wake({ enabled: true, awakeMs: 5000, now: () => t });
  assert.deepEqual(w.process('zoom in'), { act: 'ignore' });
  assert.deepEqual(w.process('hey forge'), { act: 'wake' });
  t += 2000; assert.deepEqual(w.process('zoom in'), { act: 'run', text: 'zoom in' });   // awake, and the window is renewed
  t += 4000; assert.deepEqual(w.process('zoom out'), { act: 'run', text: 'zoom out' });
  t += 6000; assert.deepEqual(w.process('zoom out'), { act: 'ignore' });                // window ran out
  assert.deepEqual(w.process('hey forge open settings'), { act: 'run', text: 'open settings' });
  w.sleep(); assert.deepEqual(w.process('pause'), { act: 'ignore' });
});

test('Segmenter.snapshot shows the open sentence', () => {
  const s = new Segmenter({ frameSeconds: 0.04 });
  assert.equal(s.snapshot(), null);
  const f = new Float32Array(64).fill(0.2);
  for (let i = 0; i < 6; i++) s.push(f, 0.2, 0.2);
  const snap = s.snapshot();
  assert.ok(snap && snap.frames.length >= 3 && snap.voiced > 0);
});
