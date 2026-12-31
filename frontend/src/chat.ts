import type { DayDetail, News, Weather } from './api.ts';
import type { DayReason } from './reasons.ts';

export interface Turn { question: string; answer: string }
/** What the page of a day shows, ready to be told in sentences. */
export interface DayTold {
  where: string; within?: string | null; since: string; made_up?: boolean;
  rating: { name: string; share: number } | null; twoWeeks?: string | null;
  counts: { name: string; value: number | null; says: string; none: string }[];
  detail: DayDetail | null; stands: string[]; facts: [string, string][];
  hours: string[]; zone: string; weather: Weather | null; sky?: string | null; reasons: DayReason[]; news: News | null;
  around: [string, string][]; years: [string, string][];
}
const MOST = 5800;                  // letters that the server takes, with some room

/** The page is short, because its headings help. A reader of the sentence alone could turn it around, so here it says in full what is compared. */
export function inFull(text: string): string {
  return text
    .replace(/^Number (\d+) of (\d+)( known)? (days|years)/, (_, place, all, known, what) => Number(place) === 1 ? `This day had the most fire of ${all}${known ?? ''} ${what}` : `Counted from the most fire, this day is number ${place} of ${all}${known ?? ''} ${what}, so ${Number(place) - 1} of them had more fire`)
    .replace(/^(Up|Down) from (\S+) to (\S+)$/, (_, way, before, now) => `${way === 'Up' ? 'More' : 'Less'} fire on this day: ${roughly(now)} on one scale, against ${roughly(before)} on the day before. Both are estimates`)
    .replace(/had only (\d+)% of the fire of (a usual [^.]+)\./, (_, part, usual) => `had ${100 - Number(part)}% less fire than ${usual}, which is ${part}% of the usual amount.`);
}

/** A figure on one scale as the page writes it, like "1,204" or "545.8", told as the estimate that it is. */
const roughly = (shown: string) => /^[\d,.]+$/.test(shown) ? about(Number(shown.replace(/,/g, ''))) : shown;
/** One scale is an estimate, so the assistant never gets a part of one. */
const about = (value: number) => value === 0 ? '0' : value < 1 ? 'less than 1' : `about ${Math.round(value)}`;
/** All of it, or a share. "100% of the fire" beside a reason sounds like a proof, so it is not said here. */
const partOf = (share: number) => share >= 99.5 ? 'All' : share < 1 ? 'Less than 1%' : `${Math.round(share)}%`;

/** The facts of the page in plain sentences. The assistant gets these and nothing else, so it can only tell what the reader sees. */
export function factsOf(day: DayTold): string {
  const said: string[] = [], add = (text: string | null | undefined) => { if (text) said.push(text.replace(/\s+/g, ' ').trim()); };
  add(`The chosen place is ${day.where}${day.within && day.within !== day.where ? `, in ${day.within}` : ''}. The record that this day is compared with starts in ${day.since}.`);
  if (day.made_up) add('ALL FIGURES HERE ARE MADE UP to try the app. Say so in every answer.');
  add(day.rating ? `Fire rating: ${day.rating.name}. This day had more fire than ${Math.min(99, Math.floor(day.rating.share))} of every 100 days since ${day.since}. That compares how much burned. It does not say on how many days there was fire.` : 'Fire rating: none, because no fire was seen or no data is known.');
  add(day.twoWeeks);
  for (const count of day.counts) add(count.value == null ? `${count.name}: ${count.none}.` : count.name === 'One scale' ? `One scale: an estimate of ${about(count.value)} (${count.says}). Fire Atlas works it out, and no satellite counted it.` : `${count.name}: ${count.value} hot spots (${count.says}).`);
  if (day.stands.length) add(`What stands out: ${day.stands.map(inFull).join(' ')}`);
  for (const [name, text] of day.facts) add(`${name}: ${inFull(text)}.`);
  const detail = day.detail;
  if (detail?.places.length) add(`Where it burned, as a share of the day's fire: ${detail.places.slice(0, 6).map(place => `${place.name} ${place.share < 1 ? 'under 1' : Math.round(place.share)}%`).join(', ')}.`);
  if (detail?.strongest) add(`Strongest hot spot: in ${detail.strongest.place}, ${Math.round(detail.strongest.frp_mw)} megawatts, seen ${detail.strongest.daynight === 'N' ? 'at night' : 'by day'} by ${detail.strongest.satellite}.`);
  if (detail?.night_percent != null) add(`${detail.night_percent}% of the hot spots were seen at night.`);
  if (day.hours.length) add(`Hot spots by hour, in ${day.zone} time: ${day.hours.join(', ')}. Other hours had none, because satellites pass only a few times a day.`);
  const air = day.weather;
  if (air?.available) {
    const parts = ([['warmest', air.warmest_c, '°C'], ['coolest', air.coolest_c, '°C'], ['usual warmest for this week of the year', air.usual_warmest_c, '°C'], ['rain that day', air.rain_mm, 'mm'], ['rain in the week before', air.rain_week_mm, 'mm'],
      ['moisture in the air', air.humidity_percent, '%'], ['wind', air.wind_kmh, 'km/h']] as [string, number | null, string][]).filter(part => part[1] != null).map(([name, value, unit]) => `${name} ${value} ${unit}`);
    add(`Weather where it burned most, from ${air.source}: ${parts.join(', ')}. ${day.sky ?? ''}`);
  } else add('Weather: not known on this page.');
  if (day.reasons.length) for (const reason of day.reasons.slice(0, 3)) add(reason.key === 'unknown' ? `Reason not known for the fire in ${reason.states.slice(0, 4).join(', ')}. ${reason.text}`
    : `Likely reason, only a guess from the place and the month: ${reason.name[0].toLowerCase()}${reason.name.slice(1)}, in ${reason.states.slice(0, 4).join(', ')}. ${partOf(reason.share)} of the day's fire was in these places. Nobody saw that this was the reason. In general: ${reason.text}`);
  else add('Likely reason: none is given on this page.');
  add(`The days around it, on one scale, all of them estimates that nobody counted: ${day.around.map(([name, value]) => `${name} ${roughly(value)}`).join(', ')}.`);
  add(`The same date in every year, on one scale, all of them estimates that nobody counted: ${day.years.map(([name, value]) => `${name} ${roughly(value)}`).join(', ')}.`);
  if (day.news?.available) for (const story of day.news.items.slice(0, 4)) add(`News story, not checked by Fire Atlas: "${story.title}" (${story.outlet}, ${story.day})${story.summary ? `. ${story.summary.slice(0, 220)}` : ''}`);
  else add('News: no story is shown on this page.');
  let text = '';
  for (const line of said) { if (text.length + line.length + 1 > MOST) break; text += `${line}\n`; }
  return text;
}

const WORD = 85, LONGEST = 9000;    // milliseconds for one word, and for a whole answer

/** How long the flame takes to say an answer. A long one is said faster, so that nobody waits. */
export function timeToSay(answer: string): number {
  return Math.min(LONGEST, WORD * (answer.match(/\S+/g)?.length ?? 0));
}

/** How many letters of an answer have been said after some milliseconds. It always ends at the end of a word. */
export function saidAfter(answer: string, gone: number): number {
  const words = [...answer.matchAll(/\S+/g)], whole = timeToSay(answer);
  if (!words.length || gone >= whole) return answer.length;
  const last = words[Math.floor(Math.max(0, gone) / whole * words.length)];
  return last.index + last[0].length;
}

/** How the flame greets a visitor, by the hour on the visitor's own clock. */
export const greetingAt = (hour: number) => hour >= 5 && hour < 12 ? 'Good morning' : hour >= 12 && hour < 17 ? 'Good afternoon' : hour >= 17 && hour < 22 ? 'Good evening' : 'Hello';

/** The same greeting with an emoji that fits the hour. An emoji belongs to a greeting only, and never stands behind an answer. */
export const helloAt = (hour: number) => { const hi = greetingAt(hour); return `${hi}! ${hi === 'Good morning' ? '☀️' : hi === 'Good evening' ? '🌙' : '👋'}`; };

/** What the flame does while nobody comes near it: it waves for a while, and after a long quiet time it falls asleep. */
export function idleMood(quiet: number): 'waving' | 'sleeping' {
  return quiet < 40_000 ? 'waving' : 'sleeping';
}

export function whyNoAnswer(why: string | undefined): string {
  return why === 'busy' ? 'Many people are asking right now. Try again in a minute.' : 'The assistant did not answer. Try again later. The page itself holds all the facts.';
}
