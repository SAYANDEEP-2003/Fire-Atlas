/**
 * Takes the README's two calendars again, when the live website holds a newer day: the circle on Home and the burning calendar,
 * each on a laptop, a tablet and a phone.
 *
 *   node scripts/circle_calendar.mjs           writes the pictures and their dates into this folder, if there is a newer day
 *   node scripts/circle_calendar.mjs --look    takes the calendars into a temporary folder in any case, and changes no file of the project
 *   node scripts/circle_calendar.mjs --wait    waits until 8:07 UTC, when a day is over and its picture is still to be taken, and says whether it is time
 *
 * It needs Node 22 and Google Chrome, no package and no key. .github/workflows/circle-calendar.yml runs it every day.
 * A page without all of its data never replaces a good picture: then that picture stays as it is, and the next run tries again.
 */
import { spawn } from 'node:child_process';
import { appendFileSync, existsSync, mkdirSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';

const SITE = process.env.SITE || 'https://fire-atlas-chi.vercel.app';
const ROOT = process.env.PROJECT || join(dirname(fileURLToPath(import.meta.url)), '..');
const README = join(ROOT, 'README.md'), IMAGES = join(ROOT, 'docs', 'images'), LOOK = join(process.env.RUNNER_TEMP || tmpdir(), 'circle-calendar');
/** `fire` is the least part of the picture that a whole ring fills with the colours of fire. On a phone the ring is smaller. */
const LAPTOP = { wide: 1360, high: 850, fire: .1 }, TABLET = { wide: 820, high: 1180, fire: .1, touch: true }, PHONE = { wide: 390, high: 844, fire: .075, touch: true };
const SHARP = 2, DAY = 86400000, MINUTE = 60000;
/** Each calendar stands beside a sentence of the README that says up to which day it runs. The sentence holds for all three screens, so these are always renewed together. */
export const RING = { files: ['home-ring.webp', 'tablet-ring.webp', 'phone-ring.webp'], name: 'circle calendar', says: 'It runs to' };
export const GRID = { files: ['calendar.webp', 'tablet-calendar.webp', 'phone-calendar.webp'], name: 'burning calendar', says: 'Its last day is' };
/** The pictures are taken at 8:07 UTC. A run that starts up to three hours early waits for it. If the day is not on the website then, the run goes on looking until 10:07. */
const START = 487 * MINUTE, EARLY = 180 * MINUTE, STOP = 607 * MINUTE;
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
const line = of => new RegExp(`${of.says} \\*\\*(\\d{1,2} [A-Z][a-z]+ \\d{4})\\*\\*`, 'g');
/** The day up to which the README says that a picture runs. */
export function readmeDay(text, of = RING) {
  const found = [...text.matchAll(line(of))], day = found.length === 1 ? readDay(found[0][1]) : NaN;
  if (Number.isNaN(day)) throw new Error(`README.md must say exactly once: ${of.says} **30 December 2026**`);
  return day;
}
export const withDay = (text, day, of = RING) => { readmeDay(text, of); return text.replace(line(of), `${of.says} **${writeDay(day)}**`); };
/** How long a run that starts now waits for 8:07 UTC, or null when it is too early or there is nothing to do. A day that is still missing from before yesterday is taken at once. */
export function untilStart(now, known) {
  const over = Math.floor(now / DAY) - 1, left = START - now % DAY;
  if (known >= over) return null;
  return known < over - 1 || left <= 0 ? 0 : left <= EARLY ? left : null;
}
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
/** The same for the burning calendar of India, which has to end on the last day that Home names. */
export function whatIsWrongThere(seen, until) {
  const { first, last } = readHeading(String(seen.heading).split('. ')[0]), days = last - first + 1;
  if (seen.error) return `the page says: ${seen.error}`;
  if (Number.isNaN(days)) return `the days are not there: ${seen.heading || 'no calendar'}`;
  if (seen.note) return `the page says: ${seen.note}`;
  if (seen.area !== 'India') return `it does not show India: ${seen.area || 'no area'}`;
  if (writeDay(first) !== '1 November 2000' || last !== until) return `it ends on ${writeDay(last)}, and Home on ${writeDay(until)}`;
  const year = Number(writeDay(until).slice(-4));
  if (seen.years.length !== year - 1999 || seen.years[0] !== year || seen.years.at(-1) !== 2000) return `the rows cannot be right: ${seen.years.at(-1)} to ${seen.years[0]}`;
  if (seen.picked !== 2020) return `the chosen year is not 2020: ${seen.picked}`;
  if (seen.unknown > days * .02) return `${seen.unknown} of ${days} days are not known`;
  if (seen.fire < days * .8) return `only ${seen.fire} of ${days} days have fire`;
  if (!seen.newest) return `the newest day is not there: ${writeDay(until)}`;
  return '';
}

/** Chrome without a window, with an empty profile of its own. It is spoken to through two pipes, so nothing listens on the network. */
async function openChrome(extra = []) {
  const places = [process.env.CHROME, '/usr/bin/google-chrome', '/opt/google/chrome/chrome', '/usr/bin/chromium'], program = places.find(place => place && existsSync(place));
  if (!program) throw new Error('Google Chrome was not found');
  const profile = mkdtempSync(join(tmpdir(), 'circle-calendar-'));
  const chrome = spawn(program, ['--headless=new', '--remote-debugging-pipe', `--user-data-dir=${profile}`, `--window-size=${LAPTOP.wide},${LAPTOP.high}`, '--hide-scrollbars', '--no-first-run', '--no-default-browser-check',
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

/** The burning calendar: every tile of a day is one "M" in the paths of its colours. */
const SEEN_THERE = `(() => {
  const clean = text => (text || '').replace(/\\s+/g, ' ').trim(), words = name => clean((document.querySelector(name) || {}).textContent), grid = document.querySelector('.day-grid svg');
  const seen = { error: words('.notice.is-error, .crash'), note: words('.demo-bar'), heading: clean(grid && grid.getAttribute('aria-label')), area: words('.page-head .is-fixed b'),
    years: [...document.querySelectorAll('.day-grid-years button')].map(row => Number(row.textContent)), picked: Number(words('.day-grid-years [aria-pressed="true"]')), unknown: 0, fire: 0, newest: false, bottom: 0, fonts: document.fonts ? document.fonts.status : 'loaded' };
  for (const path of grid ? grid.querySelectorAll(':scope > path') : []) { const tiles = path.getAttribute('d').split('M').slice(1); if (/^url/.test(path.getAttribute('fill'))) seen.unknown += tiles.length; else { seen.fire += tiles.length; seen.newest ||= tiles.some(tile => tile.startsWith(NEWEST)); } }
  if (grid) seen.bottom = Math.ceil(grid.getBoundingClientRect().bottom + scrollY);
  const top = document.querySelector('.day-grid-years button'); seen.shown = Boolean(top) && top.getBoundingClientRect().bottom < innerHeight;
  return seen; })()`;
/** Where the newest day stands in the calendar: its column, with a place for 29 February in every year, in the row on top. */
export const placeOf = day => { const date = new Date(day * DAY); return `${Date.UTC(2024, date.getUTCMonth(), date.getUTCDate()) / DAY - Date.UTC(2024, 0, 1) / DAY} 0h`; };

/** Opens the website in Chrome, and gives back what is needed to work with its page. */
async function openPage(chrome) {
  const { targetInfos } = await chrome.ask('Target.getTargets'), first = targetInfos.find(target => target.type === 'page');
  const targetId = first ? first.targetId : (await chrome.ask('Target.createTarget', { url: 'about:blank' })).targetId;
  const { sessionId } = await chrome.ask('Target.attachToTarget', { targetId, flatten: true }), page = (method, params, seconds) => chrome.ask(method, params, sessionId, seconds);
  const run = async code => { const { result, exceptionDetails: wrong } = await page('Runtime.evaluate', { expression: code, returnByValue: true, awaitPromise: true }, 120); if (wrong) throw new Error((wrong.exception?.description || wrong.text).split('\n')[0]); return result.value; };
  /** Waits until the page has drawn so many more pictures of itself. */
  const draw = async many => { const from = await run('window.__drawn'); for (let i = 0; i < 180; i++) { await rest(1000); if (await run('window.__drawn') >= from + many) return; } throw new Error('the page draws too slowly'); };
  const size = (screen, high = screen.high) => page('Emulation.setDeviceMetricsOverride', { width: screen.wide, height: high, deviceScaleFactor: SHARP, mobile: Boolean(screen.touch) });
  const go = async hash => { await page('Page.navigate', { url: 'about:blank' }); await page('Page.navigate', { url: `${SITE}/#${hash}` }); };
  const shoot = async () => {
    const picture = Buffer.from((await page('Page.captureScreenshot', { format: 'webp', quality: 80 })).data, 'base64');
    if (picture.toString('latin1', 0, 4) !== 'RIFF' || picture.toString('latin1', 8, 12) !== 'WEBP' || picture.length < 30000 || picture.length > 2000000) throw new Error(`the picture has ${picture.length} bytes, which cannot be right`);
    return picture;
  };
  await page('Page.enable'); await size(LAPTOP); await page('Page.addScriptToEvaluateOnNewDocument', { source: CLOCK });
  return { run, draw, size, go, shoot };
}
const LOOKS = Number(process.env.LOOKS ?? 90);

/** Home, where the last day of the record stands. */
async function openHome(page, today, screen = LAPTOP) {
  await page.size(screen); await page.go('home');
  // The number of days counts up when it comes into view, so the page goes there first. It is right when the server has sent every day.
  let seen = {}, wrong = 'the page did not open';
  for (let i = 0; i < LOOKS; i++) {
    await rest(2000);
    await page.run("(() => { document.documentElement.style.scrollBehavior = 'auto'; const facts = document.querySelector('.home-facts'); if (facts) facts.scrollIntoView({ block: 'center' }); })()");
    seen = await page.run(LOOKED); wrong = whatIsWrong(seen, today);
    if (!wrong) break;
  }
  if (wrong) throw new Error(wrong);
  return seen;
}
async function takeRing(page, seen, today) {
  const pictures = []; let what = '';
  for (const screen of [LAPTOP, TABLET, PHONE]) {
    if (screen !== LAPTOP) await openHome(page, today, screen);
    // The last scene of the film, where the ring is whole
    await page.run('window.scrollTo(0, innerHeight * 9.2)');
    await page.draw(200);
    const again = await page.run(LOOKED); let wrong = whatIsWrong(again, today);
    if (!wrong && again.heading !== seen.heading) wrong = 'the date changed while the pictures were taken';
    if (!wrong && again.clear < .99) wrong = 'the words beside the ring are not there';
    if (!wrong && again.fonts !== 'loaded') wrong = 'the letters are not there';
    if (!wrong && again.wide < screen.wide * SHARP * .98) wrong = `the ring is not sharp: ${again.wide} points wide`;
    if (!wrong && again.fire < screen.fire) wrong = `the ring is not whole: ${(again.fire * 100).toFixed(1)}% of a picture ${screen.wide} points wide is fire`;
    if (wrong) throw new Error(wrong);
    pictures.push(await page.shoot());
    what += `${what ? ' + ' : `${again.days.toLocaleString('en')} days, `}${(again.fire * 100).toFixed(1)}%`;
  }
  return { pictures, what: `${what} fire` };
}
/** India's calendar in the view that the README has shown from the start: the autumn of 2020 is chosen, and the newest year is the row on top. */
async function takeGrid(page, last) {
  const pictures = []; let first;
  for (const screen of [LAPTOP, TABLET, PHONE]) {
    await page.size(screen); await page.go('calendar?region=IND&start=2020-10-15&end=2020-11-15');
    const look = () => page.run(SEEN_THERE.replace('NEWEST', JSON.stringify(placeOf(last))));
    let seen = {}, wrong = 'the page did not open';
    for (let i = 0; i < LOOKS; i++) { await rest(2000); seen = await look(); wrong = whatIsWrongThere(seen, last); if (!wrong) break; }
    if (wrong) throw new Error(wrong);
    // A new row comes every year. The laptop's picture grows by that one row, so that the whole colour key under the calendar stays in it, and the tablet's when its screen is full.
    await page.size(screen, screen === LAPTOP ? screen.high + 20 + 17 * Math.max(0, seen.years.length - 27) : screen === TABLET ? Math.max(screen.high, seen.bottom + 90) : screen.high);
    await page.run('window.scrollTo(0, 0)'); await page.draw(60);
    seen = await look(); first ??= seen;
    wrong = whatIsWrongThere(seen, last) || (seen.fonts !== 'loaded' ? 'the letters are not there' : !seen.shown ? 'the newest year is outside the picture' : seen.fire !== first.fire ? 'the days changed while the pictures were taken' : '');
    if (wrong) throw new Error(wrong);
    pictures.push(await page.shoot());
  }
  return { pictures, what: `${first.years.length} years, ${first.fire.toLocaleString('en')} days with fire, ${first.unknown} not known` };
}

const tell = text => { console.log(text); if (process.env.GITHUB_STEP_SUMMARY) appendFileSync(process.env.GITHUB_STEP_SUMMARY, `${text}\n`); if (process.env.GITHUB_ACTIONS) console.log(`::notice title=Calendars::${text.replace(/%/g, '%25').replace(/[\r\n]+/g, ' ')}`); };

/** Opens the website up to three times, until every picture that is asked for is there. What is wrong with one never holds up the other. */
async function take(asked, today, due) {
  const taken = new Map(); let last, problem = '';
  for (let turn = 1; turn <= 3; turn++) {
    if (turn > 1) await rest(Number(process.env.PAUSE ?? 30000));
    let chrome; problem = '';
    try {
      try { chrome = await openChrome(); } catch (error) {
        // Some Linux machines do not let Chrome lock itself in. This one opens only our own page and is thrown away afterwards.
        if (!process.env.GITHUB_ACTIONS) throw error;
        console.log(`Once more without the sandbox: ${error.message}`); chrome = await openChrome(['--no-sandbox']);
      }
      const page = await openPage(chrome), seen = await openHome(page, today), newest = readHeading(seen.heading).last;
      if (last !== newest) { taken.clear(); last = newest; }
      for (const of of asked.filter(one => !taken.has(one) && due(one, last))) {
        try { taken.set(of, of === RING ? await takeRing(page, seen, today) : await takeGrid(page, last)); } catch (error) { problem ||= `${of.name}: ${error.message}`; }
      }
    } catch (error) { problem = error.message; } finally { await chrome?.close(); }
    if (!problem) break;
    console.log(`Try ${turn}: ${problem}`);
  }
  return { taken, last, problem };
}

async function main() {
  const look = process.argv.includes('--look'), patient = process.env.PATIENT === 'yes', text = readFileSync(README, 'utf8');
  const known = new Map([RING, GRID].map(of => [of, readmeDay(text, of)])), oldest = Math.min(...known.values());
  if (process.argv.includes('--wait')) {
    const wait = untilStart(Date.now(), oldest);
    if (wait === null) tell(oldest >= Math.floor(Date.now() / DAY) - 1 ? `The calendars run to ${writeDay(oldest)}, and no later day is over yet. Nothing to do.` : 'A new day is over, and its pictures are taken at 8:07 UTC. A later run does it.');
    else if (wait) { console.log(`Waiting ${Math.ceil(wait / MINUTE)} minutes, until 8:07 UTC.`); await rest(wait); }
    if (process.env.GITHUB_OUTPUT) appendFileSync(process.env.GITHUB_OUTPUT, `go=${wait === null ? 'no' : 'yes'}\n`);
    return;
  }
  // A day is over at midnight UTC. Until the day after the README's is over, the website cannot hold a newer one.
  const over = () => Math.floor(Date.now() / DAY) - 1;
  if (!look && oldest >= over()) return tell(`The calendars run to ${writeDay(oldest)}, and no later day is over yet. Nothing to do.`);
  let found;
  for (;;) {
    found = await take([RING, GRID], over() + 1, (of, last) => look || last > known.get(of));
    // The new day may be on its way still. Then this run looks again every five minutes.
    if (look || !patient || found.taken.size || Date.now() % DAY > STOP) break;
    console.log(`${new Date().toISOString().slice(11, 16)} UTC: ${found.problem || `the website ends on ${writeDay(found.last)}`}. Looking again in five minutes.`);
    await rest(Number(process.env.AGAIN ?? 5 * MINUTE));
  }
  const { taken, last, problem } = found, kind = ([of, { pictures, what }]) => `${of.name}, ${what}, ${pictures.map(picture => Math.round(picture.length / 1024)).join(' + ')} KB`;
  // One bad hour is no reason for a mail. The next run tries again. When it goes on for days, the run fails and GitHub writes one.
  if (problem && (look || over() + 1 - oldest > 4)) process.exitCode = 1;
  if (!taken.size) return tell(problem ? `No picture was taken, and nothing was changed: ${problem}` : `The website holds no later day than the README: ${writeDay(last)}. Nothing was changed.`);
  const save = folder => { mkdirSync(folder, { recursive: true }); for (const [of, { pictures }] of taken) of.files.forEach((file, i) => writeFileSync(join(folder, file), pictures[i])); };
  save(LOOK);
  const list = [...taken].map(kind).join('; '), left = problem ? ` Not everything was taken, and the rest stays as it was: ${problem}` : '';
  if (look) return tell(`Pictures to look at were taken. They run to ${writeDay(last)} (${list}).${left}`);
  save(IMAGES);
  let next = text; for (const of of taken.keys()) next = withDay(next, last, of);
  writeFileSync(README, next);
  if (process.env.GITHUB_OUTPUT) appendFileSync(process.env.GITHUB_OUTPUT, `day=${writeDay(last)}\nwhat=${taken.size === 2 ? 'both calendars' : `the ${[...taken.keys()][0].name}`}\n`);
  tell(`Renewed, now to ${writeDay(last)} (${list}).${left}`);
}
if (process.argv[1] && fileURLToPath(import.meta.url) === process.argv[1]) await main();
