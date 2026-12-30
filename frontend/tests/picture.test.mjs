import assert from 'node:assert/strict';
import { test } from 'node:test';
import { compose, fileName, lines } from '../src/picture.ts';

const chart = { svg: '<svg width="640" height="230"><rect width="10" height="10"/></svg>', width: 640, height: 230 };
const plain = { title: 'Every month of 2026', place: 'Odisha, India', note: 'Counted on one scale', keys: [{ label: 'One scale', colors: ['#e8692a'], kind: 'dot' }], charts: [chart] };

test('a saved picture says what it shows, where, and where the data is from', () => {
  const { svg, width, height } = compose(plain);
  for (const part of ['Every month of 2026', 'Odisha, India', 'One scale', 'NASA FIRMS', 'not a separate fire', '#e8692a']) assert.ok(svg.includes(part), part);
  assert.equal(width, 640 + 56);
  assert.ok(height > 230 + 100 && svg.includes(`height="${height}"`));
});
test('made-up data is named in the picture and never called NASA data', () => {
  const { svg } = compose({ ...plain, made_up: true });
  assert.ok(svg.includes('Made-up data') && !svg.includes('from NASA FIRMS'));
});
test('words from the page cannot become drawing orders', () => {
  const { svg } = compose({ ...plain, title: 'A <script> & "b"', keys: [{ label: '</text>', colors: ['"/><x '], kind: 'dot' }] });
  assert.ok(!svg.includes('<script>') && !svg.includes('"/><x ') && svg.includes('&lt;script&gt; &amp; &quot;b&quot;'));
});
test('long notes are broken into lines, and names of files are plain', () => {
  assert.deepEqual(lines('one two three four', 60, 9), ['one two', 'three four']);
  assert.equal(fileName('Every day', 'Côte d’Ivoire'), 'fire-atlas-every-day-cote-d-ivoire.png');
});
