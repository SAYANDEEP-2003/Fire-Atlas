import { useMemo } from 'react';
import type { Region, Selection } from '../api';
import type { Extent } from '../components/Controls';
import { day as dayName } from '../format';
import Pick, { monthOptions, yearOptions } from '../components/Pick';
import { readTime, type Option } from '../pick';
import { clockName, minutesOf, zoneName, zones, type Clock } from '../zone';

/** What has to be answered before Fire Atlas runs. Set one to false, and it becomes optional. */
export const NEEDED = { country: true, month: true };

interface Moment { year: string; month: string; day: string }
export interface Answers { country: string; state: string; from: Moment; until: Moment | null; time: string; zone: string }
export const noAnswers = (zone: string): Answers => ({ country: '', state: '', from: { year: '', month: '', day: '' }, until: null, time: '', zone });

const WHOLE = 'whole', ANY = 'any';
const timeOption = (time: string): Option => ({ value: time, label: clockName(minutesOf(time)), also: time });
/** Every half hour, and any other time that is typed. */
const HOURS: Option[] = [{ value: ANY, label: 'Any time' }, ...Array.from({ length: 48 }, (_, i) => timeOption(`${String(i >> 1).padStart(2, '0')}:${i % 2 ? '30' : '00'}`))];
const typedTime = (text: string) => { const time = readTime(text); return time ? timeOption(time) : null; };
let zoneOptions: Option[] | null = null;
const ZONES = () => zoneOptions ??= zones().map(zone => ({ value: zone, label: zoneName(zone), also: zone }));
const two = (value: string | number) => String(value).padStart(2, '0');
const daysIn = (moment: Moment) => moment.year && moment.month ? new Date(Date.UTC(Number(moment.year), Number(moment.month), 0)).getUTCDate() : 31;
const firstOf = (moment: Moment) => `${moment.year}-${two(moment.month)}-${two(moment.day || 1)}`;
const lastOf = (moment: Moment) => `${moment.year}-${two(moment.month)}-${two(moment.day || daysIn(moment))}`;

/** What is still missing, in words. An empty list means that Fire Atlas can run. */
export function missing(answers: Answers): string[] {
  const list: string[] = [];
  if (NEEDED.country && !answers.country) list.push('a country');
  if (NEEDED.month || answers.from.month || answers.from.year) { if (!answers.from.month) list.push('a month'); if (!answers.from.year) list.push('a year'); }
  if (answers.until && (!answers.until.month || !answers.until.year)) list.push('the month and year of the end');
  else if (answers.until && !list.length && lastOf(answers.until) < firstOf(answers.from)) list.push('an end that comes after the start');
  return list;
}
export function toSelection(answers: Answers, regions: Region[], extent: Extent): Selection {
  const dated = Boolean(answers.from.month && answers.from.year), start = dated ? firstOf(answers.from) : extent.first, end = dated ? lastOf(answers.until ?? answers.from) : extent.last;
  return { region: answers.country || regions[0].code, ...(answers.state ? { state: answers.state } : {}), start: start < extent.first ? extent.first : start, end: end > extent.last ? extent.last : end };
}
export const toClock = (answers: Answers): Clock => ({ time: answers.time, zone: answers.zone });

function When({ legend, value, extent, needed, alarm, onChange }: { legend: string; value: Moment; extent: Extent; needed: boolean; alarm: boolean; onChange: (value: Moment) => void }) {
  const [firstYear, lastYear] = [Number(extent.first.slice(0, 4)), Number(extent.last.slice(0, 4))];
  const outside = (year: string, month: number) => Boolean(year) && (`${year}-${two(month)}` < extent.first.slice(0, 7) || `${year}-${two(month)}` > extent.last.slice(0, 7));
  const change = (next: Partial<Moment>) => { const made = { ...value, ...next }; if (made.month && outside(made.year, Number(made.month))) made.month = ''; if (Number(made.day) > daysIn(made)) made.day = ''; onChange(made); };
  return <fieldset className="ask-when"><legend>{legend}{needed && <em>needed</em>}</legend>
    <Pick label="Month" placeholder="Month" value={value.month} invalid={alarm && !value.month} options={monthOptions(month => outside(value.year, month))} onChange={month => change({ month })} />
    <Pick label="Year" placeholder="Year" value={value.year} invalid={alarm && !value.year} options={yearOptions(Array.from({ length: lastYear - firstYear + 1 }, (_, i) => lastYear - i))} onChange={year => change({ year })} />
    <Pick label="Day" value={value.day || WHOLE} options={[{ value: WHOLE, label: 'Whole month' }, ...Array.from({ length: daysIn(value) }, (_, i) => ({ value: String(i + 1), label: String(i + 1) }))]} onChange={day => change({ day: day === WHOLE ? '' : day })} />
  </fieldset>;
}

/** The questions at the end of the Home page: where and when. */
export default function StartForm({ answers, onChange, regions, countries, states, extent, alarm, onRun }: {
  answers: Answers; onChange: (answers: Answers) => void; regions: Region[]; countries: { code: string; name: string }[]; states: string[]; extent: Extent; alarm: boolean; onRun: () => void;
}) {
  const gaps = missing(answers), stored = new Set(regions.map(region => region.code)), country = regions.find(region => region.code === answers.country);
  const set = (next: Partial<Answers>) => onChange({ ...answers, ...next });
  const lands = useMemo<Option[]>(() => [...regions.map(region => ({ value: region.code, label: region.name, also: region.code })), ...countries.filter(item => !stored.has(item.code)).map(item => ({ value: item.code, label: `${item.name} (no fire recorded)`, disabled: true }))], [regions, countries]);
  return <form className={`ask-start ${alarm && gaps.length ? 'is-alarmed' : ''}`} onSubmit={event => { event.preventDefault(); onRun(); }}>
    <div className="ask-grid"><div className="ask-side"><fieldset className="ask-where"><legend>Where?{NEEDED.country && <em>needed</em>}</legend>
      <Pick label="Country" placeholder="Type or choose a country" value={answers.country} invalid={alarm && !answers.country} options={lands} onChange={code => set({ country: code, state: '' })} />
      <Pick label="Region inside it" value={country ? answers.state || WHOLE : ''} placeholder="Choose the country first" disabled={!country} options={[{ value: WHOLE, label: `All of ${country?.name ?? 'it'}` }, ...states.map(state => ({ value: state, label: state }))]} onChange={state => set({ state: state === WHOLE ? '' : state })} />
    </fieldset>
    <fieldset className="ask-clock"><legend>What time? <small>If you want</small></legend>
      <Pick label="Time" placeholder="Like 2:30 PM" value={answers.time || ANY} options={HOURS} read={typedTime} onChange={time => set({ time: time === ANY ? '' : time })} />
      <Pick label="Time zone" value={answers.zone} options={ZONES()} onChange={zone => set({ zone })} />
    </fieldset></div>
    <div className="ask-side"><When legend={answers.until ? 'From when?' : 'When?'} value={answers.from} extent={extent} needed={NEEDED.month} alarm={alarm} onChange={from => set({ from })} />
    {answers.until ? <div className="ask-until"><When legend="Until when?" value={answers.until} extent={extent} needed={false} alarm={alarm} onChange={until => set({ until })} /><button type="button" className="link" onClick={() => set({ until: null })}>Remove the end</button></div>
      : <button type="button" className="link ask-more" onClick={() => set({ until: { ...answers.from, day: '' } })}>Add an end, for a longer time</button>}</div></div>
    <div className="ask-go"><button className="button ask-run">Run Fire Atlas</button>
      <p role="status" className={alarm && gaps.length ? 'is-error' : ''}>{gaps.length ? `Fire Atlas still needs ${gaps.length > 1 ? `${gaps.slice(0, -1).join(', ')} and ${gaps[gaps.length - 1]}` : gaps[0]}.`
        : `Ready: ${answers.state ? `${answers.state}, ` : ''}${country?.name ?? 'everything stored'}${answers.from.month ? `, ${firstOf(answers.from) === lastOf(answers.until ?? answers.from) ? dayName(firstOf(answers.from)) : `${dayName(firstOf(answers.from))} to ${dayName(lastOf(answers.until ?? answers.from))}`}` : ''}.`}</p></div>
  </form>;
}
