import assert from 'node:assert/strict';
import { test } from 'node:test';
import { askAgain, whyNoNews } from '../src/news.ts';

test('the page asks again by itself while the news is unfinished, and stops', () => {
  assert.deepEqual([askAgain(true, 0), askAgain(true, 5), askAgain(true, 24), askAgain(false, 0), askAgain(undefined, 0)], [8, 25, 0, 0, 0]);
  let seconds = 0;
  for (let asked = 0; askAgain(true, asked); asked++) seconds += askAgain(true, asked);
  assert.ok(seconds > 240 && seconds < 700);
});

test('it says plainly why there is no news, and only when that is known', () => {
  assert.equal(whyNoNews('not about', 'Odisha', '13 Jun 2026', false), 'No news reported for Odisha on 13 Jun 2026 regarding fires.');
  assert.equal(whyNoNews('no story', 'Peru', '13 Jun 2026', false), 'No news reported for Peru on 13 Jun 2026 regarding fires.');
  assert.match(whyNoNews('busy', 'Peru', '13 Jun 2026', true), /asks again by itself/);
  assert.match(whyNoNews('busy', 'Peru', '13 Jun 2026', false), /did not answer.*not known/);
  assert.match(whyNoNews('too old', 'Peru', '13 Jun 2006', false), /April 2013/);
});
