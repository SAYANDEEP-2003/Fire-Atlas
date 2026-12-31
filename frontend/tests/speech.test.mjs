import assert from 'node:assert/strict';
import { test } from 'node:test';
import { hear, joined, whyNotHeard, wordsOf } from '../src/speech.ts';

test('spoken words follow the typed ones and stay within the limit', () => {
  assert.equal(joined('Why ', ' did it  burn', 400), 'Why did it burn');
  assert.equal(joined('', 'hello', 400), 'hello');
  assert.equal(joined('typed', '', 400), 'typed');
  assert.equal(joined('', 'x'.repeat(500), 400).length, 400);
});

test('the visitor is told why nothing was heard, and that typing works', () => {
  for (const error of ['not-allowed', 'audio-capture', 'no-speech', 'no-match', 'network', 'aborted', 'slow', 'bad-grammar']) assert.match(whyNotHeard(error), /typ/i);
});

test('a part that comes again with more words does not stand there twice', () => {
  assert.equal(wordsOf(['why', 'why did', 'why did it burn']), 'why did it burn');
  assert.equal(wordsOf(['Why did it burn', ' in  Punjab ', '']), 'Why did it burn in Punjab');
  assert.equal(wordsOf(['fire', 'fires in May']), 'fire fires in May');
});

/** A browser that does only what the test tells it. */
function browser(phone = false) {
  const ears = [], said = [], states = [], troubles = [];
  const make = () => { const ear = { calls: [], start() { this.calls.push('start'); }, stop() { this.calls.push('stop'); }, abort() { this.calls.push('abort'); } }; ears.push(ear); return ear; };
  const control = hear({ make, lang: 'en-IN', phone, onWords: words => said.push(words), onHearing: state => states.push(state), onTrouble: error => troubles.push(error) });
  return { ears, said, states, troubles, control };
}
const heard = (...parts) => ({ results: parts.map(transcript => [{ transcript }]) });

test('it says connecting first, and listening only when sound is taken in', () => {
  const { ears: [ear], states, control } = browser();
  assert.deepEqual(states, ['connecting']);
  ear.onstart(); assert.deepEqual(states, ['connecting']);
  ear.onaudiostart(); ear.onspeechstart(); assert.deepEqual(states, ['connecting', 'listening']);
  control.abort(); assert.equal(states.at(-1), 'off');
});

test('every word that is heard is written, and the end after the words is no trouble', () => {
  const { ears: [ear], said, states, troubles } = browser();
  ear.onaudiostart(); ear.onresult(heard('why did')); ear.onresult(heard('why did it burn')); ear.onend();
  assert.deepEqual(said, ['why did', 'why did it burn']);
  assert.equal(states.at(-1), 'off'); assert.deepEqual(troubles, []);
});

test('an end without a word is tried once more, and then it is said', () => {
  for (const end of [ear => ear.onend(), ear => { ear.onnomatch(); ear.onend(); }, ear => { ear.onerror({ error: 'network' }); ear.onend(); }, ear => { ear.onerror({ error: 'aborted' }); ear.onend(); }]) {
    const { ears, states, troubles } = browser();
    ears[0].onaudiostart(); end(ears[0]);
    assert.equal(ears.length, 2); assert.equal(states.at(-1), 'connecting'); assert.deepEqual(troubles, []);
    end(ears[1]);
    assert.equal(ears.length, 2); assert.equal(states.at(-1), 'off'); assert.equal(troubles.length, 1); assert.ok(whyNotHeard(troubles[0]));
  }
});

test('a refused microphone is not asked again, and a language that is not known gives way to English', () => {
  const refused = browser(); refused.ears[0].onerror({ error: 'not-allowed' }); refused.ears[0].onend();
  assert.equal(refused.ears.length, 1); assert.deepEqual(refused.troubles, ['not-allowed']);
  const other = browser(); other.ears[0].onerror({ error: 'language-not-supported' }); other.ears[0].onend();
  assert.equal(other.ears[1].lang, 'en-US'); other.control.abort();
});

test('stop keeps the last words, and nothing that comes after leaving is written', () => {
  const one = browser(true); assert.equal(one.ears[0].continuous, false);
  one.ears[0].onaudiostart(); one.control.stop(); assert.deepEqual(one.ears[0].calls, ['start', 'stop']);
  one.ears[0].onresult(heard('late words')); one.ears[0].onend(); assert.deepEqual(one.said, ['late words']); assert.deepEqual(one.troubles, []);
  const two = browser(); two.ears[0].onaudiostart(); two.control.abort(); two.ears[0].onresult(heard('gone')); two.ears[0].onend();
  assert.deepEqual(two.said, []); assert.deepEqual(two.troubles, []); assert.equal(two.ears.length, 1);
});

test('a microphone that never connects ends with a reason, and so does silence after the words', t => {
  t.mock.timers.enable({ apis: ['setTimeout'] });
  const dead = browser(); dead.ears[0].onstart(); t.mock.timers.tick(8_100);
  assert.deepEqual(dead.states, ['connecting', 'off']); assert.deepEqual(dead.troubles, ['slow']); assert.equal(dead.ears[0].calls.at(-1), 'abort');
  const done = browser(); done.ears[0].onaudiostart(); done.ears[0].onresult(heard('hello')); t.mock.timers.tick(3_100);
  assert.equal(done.ears[0].calls.at(-1), 'stop'); t.mock.timers.tick(3_100); assert.equal(done.states.at(-1), 'off'); assert.deepEqual(done.troubles, []);
});
