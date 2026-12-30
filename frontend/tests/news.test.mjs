import assert from 'node:assert/strict';
import { test } from 'node:test';
import { askAgain, whyNoNews } from '../src/news.ts';

test('the page asks again by itself while the news is unfinished, and stops', () => {
  assert.deepEqual([askAgain(true, 0), askAgain(true, 5), askAgain(true, 16), askAgain(false, 0), askAgain(undefined, 0)], [8, 25, 0, 0, 0]);
  let seconds = 0;
  for (let asked = 0; askAgain(true, asked); asked++) seconds += askAgain(true, asked);
  assert.ok(seconds > 240 && seconds < 600);
});

test('it says plainly why there is no news', () => {
  assert.match(whyNoNews('not about', 'Odisha', 'India', false), /none of them is about a fire in Odisha or anywhere else in India/);
  assert.match(whyNoNews('no story', 'Peru', null, false), /no story about fires in Peru on/);
  assert.match(whyNoNews('busy', 'Peru', null, true), /asks again by itself/);
  assert.match(whyNoNews('busy', 'Peru', null, false), /did not answer/);
  assert.match(whyNoNews('too old', 'Peru', null, false), /April 2013/);
});
