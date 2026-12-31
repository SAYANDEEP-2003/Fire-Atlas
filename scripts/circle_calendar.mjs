/**
 * Takes the README's picture of the circle calendar on Home again, when the live website holds a newer day.
 *
 *   node scripts/circle_calendar.mjs           writes the picture and the date into this folder, if there is a newer day
 *   node scripts/circle_calendar.mjs --look    takes the picture into a temporary folder in any case, and changes no file of the project
 *
 * It needs Node 22 and Google Chrome, no package and no key. .github/workflows/circle-calendar.yml runs it every day.
 * A page without all of its data never replaces the good picture: then nothing is written.
 */
import { spawn } from 'node:child_process';
import { appendFileSync, existsSync, mkdirSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';

const SITE = process.env.SITE || 'https://fire-atlas-chi.vercel.app';
const ROOT = process.env.PROJECT || join(dirname(fileURLToPath(import.meta.url)), '..');
const README = join(ROOT, 'README.md'), PICTURE = join(ROOT, 'docs', 'images', 'home-ring.webp'), LOOK = join(process.env.RUNNER_TEMP || tmpdir(), 'circle-calendar');
const WIDE = 1360, HIGH = 850, SHARP = 2, DAY = 86400000;
const MONTHS = ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December'];
const rest = ms => new Promise(done => setTimeout(done, ms));

/** "30 Dec 2026", "4 Sept 2027" or "30 December 2026" as the number of that day. NaN for anything else. */
export function readDay(text) {
  const [, day, name, year] = /^(\d{1,2}) ([A-Z][a-z]{2,8}) (\d{4})$/.exec(String(text).replace(/\s+/g, ' ').trim()) || [];
  const month = name ? MONTHS.findIndex(full => full.startsWith(name.slice(0, 3))) : -1, time = month < 0 ? NaN : Date.UTC(year, month, day);
  return new Date(time).getUTCDate() === Number(day) ? time / DAY : NaN;
}
export const writeDay = number => { const date = new Date(number * DAY); return `${date.getUTCDate()} ${MONTHS[date.getUTCMonth()]} ${date.getUTCFullYear()}`; };
/** The first and the last day in "Every day from 1 Nov 2000 to 30 Dec 2026". */
export function readHeading(text) {
  const [, first, last] = /^Every day from (.+?) to (.+)$/.exec(String(text).replace(/\s+/g, ' ').trim()) || [];
  return { first: readDay(first), last: readDay(last) };
}
const LINE = /It runs to \*\*(\d{1,2} [A-Z][a-z]+ \d{4})\*\*/g;
/** The day up to which the README says that its picture runs. */
export function readmeDay(text) {
  const found = [...text.matchAll(LINE)], day = found.length === 1 ? readDay(found[0][1]) : NaN;
  if (Number.isNaN(day)) throw new Error('README.md must say exactly once: It runs to **30 December 2026**');
  return day;
}
export const withDay = (text, day) => { readmeDay(text); return text.replace(LINE, `It runs to **${writeDay(day)}**`); };
/** What is wrong with the page, or an empty text when everything that the picture shows is there. */
export function whatIsWrong(seen, today) {
  const { first, last } = readHeading(seen.heading);
  if (seen.error) return `the page says: ${seen.error}`;
  if (Number.isNaN(first) || Number.isNaN(last)) return `the dates are not there: ${seen.heading || 'no heading'}`;
  if (writeDay(first) !== '1 November 2000' || last > today) return `the dates cannot be right: ${seen.heading}`;
  if (!seen.world) return 'it does not show the whole world';
  if (seen.mark) return `it is marked as ${seen.mark}`;
  if (seen.days < (last - first + 1) * .99) return `only ${seen.days} of ${last - first + 1} days are there`;
  if (seen.satellites < 4) return `only ${seen.satellites} satellites are there`;
  return '';
}

/** Chrome without a window, with an empty profile of its own. It is spoken to through two pipes, so nothing listens on the network. */
async function openChrome(extra = []) {
  const places = [process.env.CHROME, '/usr/bin/google-chrome', '/opt/google/chrome/chrome', '/usr/bin/chromium'], program = places.find(place => place && existsSync(place));
  if (!program) throw new Error('Google Chrome was not found');
  const profile = mkdtempSync(join(tmpdir(), 'circle-calendar-'));
  const chrome = spawn(program, ['--headless=new', '--remote-debugging-pipe', `--user-data-dir=${profile}`, `--window-size=${WIDE},${HIGH}`, '--hide-scrollbars', '--no-first-run', '--no-default-browser-check',
    '--disable-dev-shm-usage', '--lang=en-GB', ...extra, 'about:blank'], { stdio: ['ignore', 'ignore', 'pipe', 'pipe', 'pipe'] });
  const waiting = new Map(); let count = 0, left = Buffer.alloc(0), said = '', over = '';
  const end = why => { over ||= why; for (const { no } of waiting.values()) no(new Error(over)); waiting.clear(); };
  chrome.on('error', error => end(`Chrome did not start: ${error.message}`));
  chrome.on('exit', code => end(`Chrome closed (${code}). ${said.slice(-300)}`));
  chrome.stderr.on('data', part => { said = (said + part).slice(-2000); });
  chrome.stdio[3].on('error', () => undefined); chrome.stdio[4].on('error', () => undefined);
  chrome.stdio[4].on('data', part => {
    left = Buffer.concat([left, part]);
    for (let at = left.indexOf(0); at >= 0; at = left.indexOf(0)) {
      const answer = JSON.parse(left.subarray(0, at).toString('utf8')), asked = waiting.get(answer.id); left = left.subarray(at + 1);
      if (!asked) continue;      // news about the page, not an answer
      waiting.delete(answer.id); if (answer.error) asked.no(new Error(`${asked.method}: ${answer.error.message}`)); else asked.yes(answer.result);
    }
  });
  const ask = (method, params = {}, sessionId = undefined, seconds = 90) => new Promise((yes, no) => {
    if (over) return no(new Error(over));
    const id = ++count, timer = setTimeout(() => { waiting.delete(id); no(new Error(`${method}: no answer in ${seconds} seconds`)); }, seconds * 1000);
    waiting.set(id, { method, yes: value => { clearTimeout(timer); yes(value); }, no: error => { clearTimeout(timer); no(error); } });
    chrome.stdio[3].write(`${JSON.stringify({ id, method, params, sessionId })}\0`);
  });
  const close = async () => { await ask('Browser.close', {}, undefined, 5).catch(() => undefined); await rest(500); chrome.kill('SIGKILL'); try { rmSync(profile, { recursive: true, force: true, maxRetries: 5 }); } catch { /* the machine is thrown away */ } };
  try { await ask('Browser.getVersion', {}, undefined, 60); return { ask, close }; } catch (error) { await close(); throw error; }
}

/**
 * Home draws with less detail on a slow computer, and GitHub's have no graphics card. So the page gets a clock of its own that counts
 * pictures and not seconds: every picture takes 16 ms there, however long it really takes, and the ring is drawn in full.
 */
const CLOCK = `(() => { let now = performance.now(); const next = window.requestAnimationFrame.bind(window); window.__drawn = 0;
  const tick = () => { now += 16; window.__drawn++; next(tick); }; next(tick);
  performance.now = () => now; window.requestAnimationFrame = then => next(() => then(now)); })()`;
const LOOKED = `(() => {
  const clean = text => (text || '').replace(/\\s+/g, ' ').trim(), last = [...document.querySelectorAll('.film-text')].pop(), box = document.querySelector('.film-stage canvas');
  const seen = { drawn: window.__drawn, error: clean((document.querySelector('.notice.is-error, .crash') || {}).textContent), heading: clean(last && last.querySelector('h2') ? last.querySelector('h2').textContent : ''),
    world: /This is the whole world\\./.test(last ? last.textContent : ''), satellites: last ? last.querySelectorAll('li').length : 0, mark: clean((document.querySelector('.film-mark') || {}).textContent),
    days: Number(clean((document.querySelector('.home-facts strong') || {}).textContent).replace(/\\D/g, '')), clear: last ? Number(getComputedStyle(last).opacity) : 0, fonts: document.fonts ? document.fonts.status : 'loaded', wide: box ? box.width : 0, fire: 0 };
  if (box && box.width) { const { data } = box.getContext('2d').getImageData(0, 0, box.width, box.height); let fire = 0, all = 0; for (let i = 0; i < data.length; i += 4 * 37) { all++; if (data[i] > 140 && data[i] > data[i + 1] && data[i] > 1.6 * data[i + 2]) fire++; } seen.fire = fire / all; }
  return seen; })()`;

async function takePicture(chrome, today) {
  const { targetInfos } = await chrome.ask('Target.getTargets'), first = targetInfos.find(target => target.type === 'page');
  const targetId = first ? first.targetId : (await chrome.ask('Target.createTarget', { url: 'about:blank' })).targetId;
  const { sessionId } = await chrome.ask('Target.attachToTarget', { targetId, flatten: true }), page = (method, params, seconds) => chrome.ask(method, params, sessionId, seconds);
  const run = async code => { const { result, exceptionDetails: wrong } = await page('Runtime.evaluate', { expression: code, returnByValue: true, awaitPromise: true }, 120); if (wrong) throw new Error((wrong.exception?.description || wrong.text).split('\n')[0]); return result.value; };
  /** Waits until the page has drawn so many more pictures of itself. */
  const draw = async many => { const from = await run('window.__drawn'); for (let i = 0; i < 180; i++) { await rest(1000); if (await run('window.__drawn') >= from + many) return; } throw new Error('the page draws too slowly'); };
  await page('Page.enable');
  await page('Emulation.setDeviceMetricsOverride', { width: WIDE, height: HIGH, deviceScaleFactor: SHARP, mobile: false });
  await page('Page.addScriptToEvaluateOnNewDocument', { source: CLOCK });
  await page('Page.navigate', { url: `${SITE}/#home` });
  // The number of days counts up when it comes into view, so the page goes there first. It is right when the server has sent every day.
  let seen = {}, wrong = 'the page did not open';
  for (let i = 0; i < Number(process.env.LOOKS ?? 90); i++) {
    await rest(2000);
    await run("(() => { document.documentElement.style.scrollBehavior = 'auto'; const facts = document.querySelector('.home-facts'); if (facts) facts.scrollIntoView({ block: 'center' }); })()");
    seen = await run(LOOKED); wrong = whatIsWrong(seen, today);
    if (!wrong) break;
  }
  if (wrong) throw new Error(wrong);
  // The last scene of the film, where the ring is whole
  await run('window.scrollTo(0, innerHeight * 9.2)');
  await draw(200);
  const again = await run(LOOKED); wrong = whatIsWrong(again, today);
  if (!wrong && again.heading !== seen.heading) wrong = 'the date changed while the picture was taken';
  if (!wrong && again.clear < .99) wrong = 'the words beside the ring are not there';
  if (!wrong && again.fonts !== 'loaded') wrong = 'the letters are not there';
  if (!wrong && again.wide < WIDE * SHARP * .98) wrong = `the ring is not sharp: ${again.wide} points wide`;
  if (!wrong && again.fire < .1) wrong = `the ring is not whole: ${(again.fire * 100).toFixed(1)}% of the picture is fire`;
  if (wrong) throw new Error(wrong);
  const picture = Buffer.from((await page('Page.captureScreenshot', { format: 'webp', quality: 80 })).data, 'base64');
  if (picture.toString('latin1', 0, 4) !== 'RIFF' || picture.toString('latin1', 8, 12) !== 'WEBP' || picture.length < 100000 || picture.length > 2000000) throw new Error(`the picture has ${picture.length} bytes, which cannot be right`);
  return { picture, last: readHeading(again.heading).last, seen: again };
}

const tell = text => { console.log(text); if (process.env.GITHUB_STEP_SUMMARY) appendFileSync(process.env.GITHUB_STEP_SUMMARY, `${text}\n`); if (process.env.GITHUB_ACTIONS) console.log(`::notice title=Circle calendar::${text.replace(/%/g, '%25').replace(/[\r\n]+/g, ' ')}`); };

async function main() {
  const look = process.argv.includes('--look'), today = Math.floor(Date.now() / DAY), text = readFileSync(README, 'utf8'), known = readmeDay(text);
  // A day is over at midnight UTC. Until the day after the README's is over, the website cannot hold a newer one.
  if (!look && known >= today - 1) return tell(`The picture runs to ${writeDay(known)}, and no later day is over yet. Nothing to do.`);
  let taken, problem;
  for (let turn = 1; turn <= 3 && !taken; turn++) {
    if (turn > 1) await rest(Number(process.env.PAUSE ?? 30000));
    let chrome;
    try {
      try { chrome = await openChrome(); } catch (error) {
        // Some Linux machines do not let Chrome lock itself in. This one opens only our own page and is thrown away afterwards.
        if (!process.env.GITHUB_ACTIONS) throw error;
        console.log(`Once more without the sandbox: ${error.message}`); chrome = await openChrome(['--no-sandbox']);
      }
      taken = await takePicture(chrome, today);
    } catch (error) { problem = error.message; console.log(`Try ${turn}: ${problem}`); } finally { await chrome?.close(); }
  }
  if (!taken) {
    tell(`No picture was taken, and nothing was changed: ${problem}`);
    // One bad hour is no reason for a mail. The next run tries again. When it goes on for days, the run fails and GitHub writes one.
    if (look || today - known > 4) process.exitCode = 1;
    return;
  }
  const { picture, last, seen } = taken;
  mkdirSync(LOOK, { recursive: true }); writeFileSync(join(LOOK, 'home-ring.webp'), picture);
  const what = `${seen.days.toLocaleString('en')} days, ${(seen.fire * 100).toFixed(1)}% fire, ${Math.round(picture.length / 1024)} KB`;
  if (look) return tell(`A picture to look at was taken. It runs to ${writeDay(last)} (${what}). The one in the README runs to ${writeDay(known)}.`);
  if (last <= known) return tell(`The website holds no later day than the README: ${writeDay(last)}. Nothing was changed.`);
  writeFileSync(PICTURE, picture); writeFileSync(README, withDay(text, last));
  if (process.env.GITHUB_OUTPUT) appendFileSync(process.env.GITHUB_OUTPUT, `day=${writeDay(last)}\n`);
  tell(`The circle calendar now runs to ${writeDay(last)} (${what}).`);
}
if (process.argv[1] && fileURLToPath(import.meta.url) === process.argv[1]) await main();
