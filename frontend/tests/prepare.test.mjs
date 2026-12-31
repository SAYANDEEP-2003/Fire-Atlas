import assert from 'node:assert/strict';
import { test } from 'node:test';
import { prepareAll, sizeOf } from '../src/prepare.ts';

const says = (status = 200, size) => new Response(status === 204 ? null : status === 422 || status === 504 ? '{"detail":"There are too many hot spots."}' : 'month,n\r\n1,2\r\n', { status, headers: size ? { 'X-File-Size': size } : {} });
const wanted = [{ to: '/months.csv?a=1' }, { to: '/spots.csv?a=1', long: true }];
const run = async (...answers) => {
  const asked = [], made = [];
  const files = await prepareAll(wanted, new AbortController().signal, made, async address => { asked.push(address); return answers[asked.length - 1]; }, file => `blob:${file.size}`);
  return { files, asked, made };
};

test('short files are kept in the page, and a long one stays with the server', async () => {
  const { files, asked, made } = await run(says(), says(204, '97400000'));
  assert.deepEqual(files, [{ url: 'blob:14', size: '1 KB' }, { url: '/spots.csv?a=1', size: 'About 97.4 MB' }]);
  assert.deepEqual([asked, made], [['/months.csv?a=1', '/spots.csv?a=1&check=true'], ['blob:14']]);
  assert.deepEqual((await run(says(), says())).files[1], { url: 'blob:14', size: '1 KB' });
});

test('a list that is too long to be made does not lock the other files for ever', async () => {
  for (const status of [422, 504]) assert.deepEqual((await run(says(), says(status))).files, [{ url: 'blob:14', size: '1 KB' }, { why: 'There are too many hot spots.' }]);
});

test('one file that fails keeps all of them closed', async () => {
  await assert.rejects(run(says(500), says()));
  await assert.rejects(run(says(422), says()));
  await assert.rejects(run(says(), says(503)));
});

test('the name of a file comes from the server, which marks made-up data in it', async () => {
  const named = new Response('a', { headers: { 'Content-Disposition': 'attachment; filename="DEMO-fire-atlas-per-month.csv"' } });
  assert.equal((await run(named, says())).files[0].name, 'DEMO-fire-atlas-per-month.csv');
});

test('sizes read like those of a computer', () => {
  assert.deepEqual([180, 23_400, 999_400, 1_520_000, 214_600_000].map(sizeOf), ['1 KB', '23 KB', '999 KB', '1.5 MB', '215 MB']);
});
