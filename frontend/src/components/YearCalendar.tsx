import { useEffect, useMemo, useState, type KeyboardEvent } from 'react';
import type { DayRecord } from '../api';
import { DIVERGING, RAMPS, rampColor, share } from '../colors';
import { MONTHS, addDays, day, daysBetween, number, rankName } from '../format';

export type DayView = 'amount' | 'usual';
const SEEN: Record<string, string> = { M: 'Seen by MODIS', V: 'Seen by VIIRS', B: 'Seen by MODIS and VIIRS', '-': 'Not known' };
/** The place among other years, in five steps, with grey for "about usual". */
const RANKS = [{ upTo: 3, color: DIVERGING[0] }, { upTo: 20, color: DIVERGING[1] }, { upTo: 79, color: '#243142' }, { upTo: 96, color: '#b3521f' }, { upTo: 100, color: '#ff8a3d' }];
const inkOn = (color: string) => {
  const [r, g, b] = color.startsWith('#') ? [1, 3, 5].map(i => parseInt(color.slice(i, i + 2), 16)) : color.match(/\d+/g)!.map(Number);
  return r * 299 + g * 587 + b * 114 > 140000 ? '#15110d' : '#f3efe6';
};

/** One year as twelve months. Point at a day, or use the arrow keys, and the line on top says what is there. A click, a tap or Enter opens the day. */
export default function YearCalendar({ record, view, unit, year, picked, from, until, onOpen, onPoint }: {
  /** The chosen dates. A line runs under them. */
  from: string; until: string;
  record: DayRecord; view: DayView; unit: string; year: number; picked: string | null; onOpen: (iso: string) => void; onPoint: (iso: string) => void;
}) {
  const [cursor, setCursor] = useState<string | null>(null);
  // One colour scale for the whole record, so that a bright day in one year equals a bright day in another.
  const top = useMemo(() => {
    const amounts = record.values.filter((value): value is number => value != null && value > 0).sort((a, b) => a - b);
    return amounts[Math.floor(amounts.length * .985)] ?? 1;
  }, [record]);
  const indexOf = (iso: string) => iso < record.first || iso > record.last ? -1 : daysBetween(record.first, iso) - 1;
  const colorOf = (index: number) => {
    const value = record.values[index], rank = record.usual[index];
    if (value == null || (view === 'usual' && rank == null)) return null;
    if (view === 'usual') return RANKS.find(step => rank! <= step.upTo)!.color;
    return value <= 0 ? '#141f2c' : rampColor(RAMPS.ember.stops, Math.min(1, share(value, top)));
  };
  const busiest = useMemo(() => {
    let best = -1;
    for (let iso = `${year}-01-01`; iso.startsWith(String(year)); iso = addDays(iso, 1)) { const i = indexOf(iso); if (i >= 0 && (record.values[i] ?? 0) > (record.values[best] ?? 0)) best = i; }
    return best < 0 ? null : addDays(record.first, best);
  }, [record, year]);
  const mine = picked?.startsWith(String(year)) ? picked : null;
  const shown = cursor?.startsWith(String(year)) ? cursor : mine;
  const at = shown ? indexOf(shown) : -1;
  // Whoever rests on a day for a moment will probably open it, so its details are asked for now.
  const rested = cursor && at >= 0 ? cursor : null;
  useEffect(() => { if (!rested) return; const timer = setTimeout(() => onPoint(rested), 160); return () => clearTimeout(timer); }, [rested, onPoint]);
  const said = !shown ? busiest ? <>The busiest day was <b>{day(busiest)}</b>, with {number(record.values[indexOf(busiest)], 0)} {unit}.</> : `No days of ${year} are known here.`
    : at < 0 || record.values[at] == null ? <><b>{day(shown)}</b>: not known</>
      : <><b>{day(shown)}</b>: {number(record.values[at], record.values[at]! < 10 ? 1 : 0)} {unit}. The two weeks around it: {rankName(record.usual[at])}. {SEEN[record.seen[at]]}.</>;
  // The line says nothing when it runs under the whole year.
  const marked = until >= `${year}-01-01` && from <= `${year}-12-31` && (from > `${year}-01-01` || until < (record.last < `${year}-12-31` ? record.last : `${year}-12-31`));
  const open = (iso: string) => { setCursor(iso); if (indexOf(iso) >= 0) onOpen(iso); };
  const move = (event: KeyboardEvent) => {
    if (event.key === 'Enter' && shown) { event.preventDefault(); return open(shown); }
    const step = ({ ArrowLeft: -1, ArrowRight: 1, ArrowUp: -7, ArrowDown: 7 } as Record<string, number>)[event.key];
    if (!step) return;
    event.preventDefault();
    const next = addDays(shown ?? busiest ?? `${year}-01-01`, shown ? step : 0);
    if (next.startsWith(String(year))) setCursor(next);
  };

  return <div className="year">
    <p id="month-said" className="day-said" aria-live="polite">{said}{mine && at >= 0 && shown === mine && <> <button className="link" onClick={() => open(mine)}>Open this day</button></>}</p>
    <div className="year-months" tabIndex={0} role="application" aria-label={`Every day of ${year}. Arrow keys move by day and by week, Enter opens the day.`} aria-describedby="month-said" onKeyDown={move} onMouseLeave={() => setCursor(null)}>
      {MONTHS.map((name, m) => {
        const month = `${year}-${String(m + 1).padStart(2, '0')}`;
        const gap = (new Date(Date.UTC(year, m, 1)).getUTCDay() + 6) % 7, length = new Date(Date.UTC(year, m + 1, 0)).getUTCDate();
        return <section key={name} className="year-month"><h3>{name}</h3><div>
          {['M', 'T', 'W', 'T', 'F', 'S', 'S'].map((letter, i) => <small key={i} aria-hidden="true">{letter}</small>)}
          {Array.from({ length }, (_, d) => {
            const iso = `${month}-${String(d + 1).padStart(2, '0')}`, color = colorOf(indexOf(iso));
            return <i key={iso} className={`${color ? '' : 'is-unknown'} ${iso === shown ? 'is-here' : ''} ${iso === mine ? 'is-picked' : ''} ${indexOf(iso) >= 0 ? 'is-open' : ''} ${marked && iso >= from && iso <= until ? 'is-dated' : ''}`} style={{ ...(color ? { background: color, color: inkOn(color) } : {}), ...(d ? {} : { gridColumnStart: gap + 1 }) }}
              onMouseEnter={() => setCursor(iso)} onClick={() => open(iso)}>{d + 1}</i>;
          })}</div></section>;
      })}
    </div>
    <div className="scale-key">{view === 'amount'
      ? <><span>No fire</span><i style={{ background: `linear-gradient(90deg, #141f2c 0 9%, ${RAMPS.ember.stops.join(',')})` }} /><span>Most fire</span></>
      : <><span>Less than usual</span><i className="key-ranks">{RANKS.map(step => <b key={step.color} style={{ background: step.color }} />)}</i><span>More than usual</span></>}
      <span><i className="key-unknown" />Not known</span>{marked && <span><i className="key-dates" />Your dates</span>}</div>
  </div>;
}
