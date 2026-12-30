import { useMemo, useState, type KeyboardEvent, type MouseEvent } from 'react';
import type { DayRecord } from '../api';
import { DIVERGING, RAMPS, rampColor, share } from '../colors';
import { SHORT_MONTHS, addDays, day, daysBetween, number, rankName } from '../format';

export type DayView = 'amount' | 'usual';
const SHADES = 12;
const LENGTHS = [31, 29, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31];
const STARTS = LENGTHS.map((_, i) => LENGTHS.slice(0, i).reduce((a, b) => a + b, 0));
const SEEN: Record<string, string> = { M: 'Seen by MODIS', V: 'Seen by VIIRS', B: 'Seen by MODIS and VIIRS', '-': 'Not known' };
/** The place among other years, in five steps, with grey for "about usual". */
const RANKS = [{ upTo: 3, color: DIVERGING[0] }, { upTo: 20, color: DIVERGING[1] }, { upTo: 79, color: '#243142' }, { upTo: 96, color: '#b3521f' }, { upTo: 100, color: '#ff8a3d' }];

/** The column of a day: 0 to 365, with a place for 29 February in every year. */
const columnOf = (iso: string) => STARTS[Number(iso.slice(5, 7)) - 1] + Number(iso.slice(8, 10)) - 1;
const isoOf = (year: number, column: number) => {
  const month = STARTS.findIndex((start, i) => column < start + LENGTHS[i]);
  return `${year}-${String(month + 1).padStart(2, '0')}-${String(column - STARTS[month] + 1).padStart(2, '0')}`;
};

/** One row per year and one column per day. Arrow keys move through the days, and the line below says what is there. */
export default function DayGrid({ record, view, unit, picked, from, until, onPick }: {
  /** The chosen dates. A line runs under them. */
  from: string; until: string;
  record: DayRecord; view: DayView; unit: string; picked?: number; onPick: (year: number) => void;
}) {
  const [cursor, setCursor] = useState<string | null>(null);
  const [firstYear, lastYear] = [Number(record.first.slice(0, 4)), Number(record.last.slice(0, 4))];
  const rows = lastYear - firstYear + 1;
  const shapes = useMemo(() => {
    const amounts = record.values.filter((value): value is number => value != null && value > 0).sort((a, b) => a - b);
    const top = amounts[Math.floor(amounts.length * .985)] ?? 1;
    const paths = new Map<string, string>();
    let iso = record.first;
    record.values.forEach((value, i) => {
      if (i) iso = addDays(iso, 1);
      const rank = record.usual[i];
      const color = value == null ? 'unknown' : view === 'usual' ? (rank == null ? 'unknown' : RANKS.find(step => rank <= step.upTo)!.color)
        : value <= 0 ? 'none' : rampColor(RAMPS.ember.stops, Math.ceil(Math.min(1, share(value, top)) * SHADES) / SHADES);
      if (color === 'none') return;
      // In a year without 29 February, the 28th is drawn over both days, so that the row has no gap.
      const width = iso.endsWith('02-28') && !addDays(iso, 1).endsWith('29') ? 2 : 1;
      const place = `M${columnOf(iso)} ${lastYear - Number(iso.slice(0, 4))}h${width}v.86h-${width}z`;
      paths.set(color, (paths.get(color) ?? '') + place);
    });
    return [...paths];
  }, [record, view, lastYear]);

  const marked = from > record.first || until < record.last;
  const under = !marked ? [] : Array.from({ length: rows }, (_, i) => lastYear - i).flatMap(year => { const [start, end] = [from > `${year}-01-01` ? from : `${year}-01-01`, until < `${year}-12-31` ? until : `${year}-12-31`]; return start <= end ? [{ year, x: columnOf(start), width: columnOf(end) - columnOf(start) + 1 }] : []; });
  const at = (event: MouseEvent<SVGSVGElement>) => {
    const box = event.currentTarget.getBoundingClientRect();
    const column = Math.min(365, Math.max(0, Math.floor((event.clientX - box.left) / box.width * 366)));
    const row = Math.min(rows - 1, Math.max(0, Math.floor((event.clientY - box.top) / box.height * rows)));
    return isoOf(lastYear - row, column);
  };
  const move = (event: KeyboardEvent) => {
    const now = cursor ?? record.last;
    const [year, column] = [Number(now.slice(0, 4)), columnOf(now)];
    const steps: Record<string, () => string> = { ArrowLeft: () => addDays(now, -1), ArrowRight: () => addDays(now, 1), ArrowUp: () => isoOf(year + 1, column), ArrowDown: () => isoOf(year - 1, column),
      Home: () => `${year}-01-01`, End: () => `${year}-12-31` };
    const next = steps[event.key]?.();
    if (event.key === 'Enter' && cursor) onPick(year);
    if (!next) return;
    event.preventDefault();
    if (next >= record.first && next <= record.last) setCursor(next);
  };
  const index = cursor && cursor >= record.first && cursor <= record.last ? daysBetween(record.first, cursor) - 1 : -1;
  const exists = index >= 0 && !Number.isNaN(Date.parse(cursor!)) && addDays(record.first, index) === cursor;
  const said = !exists ? 'Point at a day, or tap it, to read it. The arrow keys work too.' : record.values[index] == null ? `${day(cursor)}: not known`
    : `${day(cursor)}: ${number(record.values[index], 1)} ${unit}. The two weeks around it: ${rankName(record.usual[index])}. ${SEEN[record.seen[index]]}.`;

  return <div className="day-grid">
    <div className="day-grid-months" aria-hidden="true"><span />{SHORT_MONTHS.map((name, i) => <span key={name} style={{ gridColumn: `${STARTS[i] + 2} / span ${LENGTHS[i]}` }}>{name}</span>)}</div>
    <div className="day-grid-body">
      <div className="day-grid-years">{Array.from({ length: rows }, (_, i) => lastYear - i).map(year =>
        <button key={year} aria-pressed={year === picked} onClick={() => onPick(year)}>{year}</button>)}</div>
      <svg viewBox={`0 0 366 ${rows}`} preserveAspectRatio="none" style={{ height: rows * 17 }} tabIndex={0} role="application"
        aria-label={`Every day from ${day(record.first)} to ${day(record.last)}. Arrow keys move by day and by year.`} aria-describedby="day-said"
        onMouseMove={event => setCursor(at(event))} onMouseLeave={() => setCursor(null)} onClick={event => onPick(Number(at(event).slice(0, 4)))} onKeyDown={move}>
        <defs><pattern id="not-known" width="3" height=".5" patternUnits="userSpaceOnUse"><rect width="3" height=".22" fill="#2c3b4e" /></pattern></defs>
        {Array.from({ length: rows }, (_, i) => <rect key={i} x="0" y={i} width="366" height=".86" fill={lastYear - i === picked ? '#1d2b3c' : '#141f2c'} />)}
        {shapes.map(([color, path]) => <path key={color} d={path} fill={color === 'unknown' ? 'url(#not-known)' : color} />)}
        {under.map(line => <rect key={line.year} x={line.x} y={lastYear - line.year + .86} width={line.width} height=".14" fill="#f3efe6" />)}
        {exists && <rect x={columnOf(cursor!) - .4} y={lastYear - Number(cursor!.slice(0, 4)) - .06} width="1.8" height=".98" fill="none" stroke="#fff" strokeWidth="1.5" vectorEffect="non-scaling-stroke" />}
      </svg>
    </div>
    <p id="day-said" className="day-said" aria-live="polite">{said}</p>
    <div className="scale-key">{view === 'amount'
      ? <><span>No fire</span><i style={{ background: `linear-gradient(90deg, #141f2c 0 9%, ${RAMPS.ember.stops.join(',')})` }} /><span>Most fire</span></>
      : <><span>Less than usual</span><i className="key-ranks">{RANKS.map(step => <b key={step.color} style={{ background: step.color }} />)}</i><span>More than usual</span></>}
      <span><i className="key-unknown" />Not known</span>{marked && <span><i className="key-dates" />Your dates</span>}</div>
  </div>;
}
