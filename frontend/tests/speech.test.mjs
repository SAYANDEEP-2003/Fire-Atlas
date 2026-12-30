import assert from 'node:assert/strict';
import { test } from 'node:test';
import { joined, whyNotHeard } from '../src/speech.ts';

test('spoken words follow the typed ones and stay within the limit', () => {
  assert.equal(joined('Why ', ' did it  burn', 400), 'Why did it burn');
  assert.equal(joined('', 'hello', 400), 'hello');
  assert.equal(joined('typed', '', 400), 'typed');
  assert.equal(joined('', 'x'.repeat(500), 400).length, 400);
});

test('the visitor is told why nothing was heard, and that typing works', () => {
  for (const error of ['not-allowed', 'audio-capture', 'no-speech', 'network', 'bad-grammar']) assert.match(whyNotHeard(error), /typ/i);
  assert.equal(whyNotHeard('aborted'), '');
});
