import { useCallback, useEffect, useMemo, useRef, useState, type ReactNode, type RefObject } from 'react';
import { areaQuery, askAhead, link, useApi, type DayRecord, type Measure, type Seasons, type Series } from '../api';
import { INK, SERIES } from '../colors';
import Chart, { axis, tip, tipHead, tooltip } from '../components/Chart';
import DayGrid, { type DayView } from '../components/DayGrid';
import MonthDays from '../components/MonthDays';
import YearBar from '../components/YearBar';
import YearCalendar from '../components/YearCalendar';
import YearSeason from '../components/YearSeason';
import { Choice, Icon, Panel, Waiting } from '../components/ui';
import { MONTHS, SHORT_MONTHS, compact, number } from '../format';
import { allOf, dayNeeds } from '../needs';
import type { PageProps, Steps } from './types';

const UNIT: Record<Measure, string> = { harmonized: 'on one scale', modis: 'MODIS detections', viirs: 'VIIRS detections' };
const NAME: Record<Measure, string> = { harmonized: 'On one scale', modis: 'MODIS', viirs: 'VIIRS' };
const LABEL: Record<Measure, string> = { harmonized: 'on one scale', modis: 'in MODIS detections', viirs: 'in VIIRS detections' };

type StepName = 'season' | 'month' | 'days';

/** Four steps, each opened by the one before it: all years, one year with its fire season, one month, one day. */
export default function CalendarPage({ selection, status, frame, outline, version, steps, onSteps, onDay, cameBack }: PageProps & {
  steps: Steps; onSteps: (steps: Steps) => void; onDay: (iso: string) => void; cameBack: boolean;
}) {
  const [measure, setMeasure] = useState<Measure>('harmonized');
  const [view, setView] = useState<DayView>('amount');
  const place = areaQuery(selection, false);
  const monthly = useApi<Series>(link('/series', `${place}&period=month`), version);
  const days = useApi<DayRecord>(link('/days', `${place}&measure=${measure}`), version);
  const scaled = useApi<DayRecord>(link('/days', `${place}&measure=harmonized`), version);
  const seasons = useApi<Seasons>(link('/seasons', place), version);
  // A day opens from here, so what its page needs beside the day itself is asked for once this page has its own answers.
  const point = useCallback((iso: string) => askAhead(allOf(dayNeeds(selection, iso)), version), [selection, version]);
  useEffect(() => { if (days.data?.available) point(days.data.last); }, [days.data, point]);
  const rows = monthly.data?.series ?? [];
  const byMonth = useMemo(() => new Map(rows.map(row => [row.period_start.slice(0, 7), row])), [rows]);
  const years = useMemo(() => [...new Set(rows.map(row => Number(row.period_start.slice(0, 4))))].sort((a, b) => b - a), [rows]);
  const wished = steps.year ?? Number(selection.end.slice(0, 4)), year = years.includes(wished) ? wished : years[0];
  // Another year keeps the open month, so that the same month can be read in every year.
  const setYear = (next: number) => onSteps({ year: next, month: steps.month, day: null });

  const count = <Choice label="Count" value={measure} onChange={setMeasure} options={[{ value: 'harmonized', label: 'One scale' }, { value: 'modis', label: 'MODIS' }, { value: 'viirs', label: 'VIIRS' }]} />;
  const colours = <Choice label="What the colours say" value={view} onChange={setView} options={[{ value: 'amount', label: 'How much' }, { value: 'usual', label: 'Against usual' }]} />;
  const found = seasons.data?.seasons ?? [];
  const season = useRef<HTMLDivElement>(null), month = useRef<HTMLDivElement>(null), boxes = useRef<HTMLDivElement>(null);
  const [goal, setGoal] = useState<{ step: StepName; soft: boolean } | null>(cameBack ? { step: 'days', soft: false } : null);
  const ready = Boolean(year && days.data?.available);
  useEffect(() => {
    const target = goal && ready ? { season, month, days: boxes }[goal.step].current : null;
    if (!target) return;
    const still = !goal!.soft || window.matchMedia('(prefers-reduced-motion: reduce)').matches;
    target.focus({ preventScroll: true });
    target.scrollIntoView({ behavior: still ? 'auto' : 'smooth', block: 'start' });
    setGoal(null);
  }, [goal, ready]);
  const openYear = (next: number) => { setYear(next); setGoal({ step: 'season', soft: true }); };
  const openMonth = (next: number) => { onSteps({ year, month: next, day: null }); setGoal({ step: 'month', soft: true }); };
  const openInYear = (iso: string) => { onSteps({ year, month: steps.month, day: iso }); setGoal({ step: 'days', soft: true }); };
  const touch = useRef<[number, number] | null>(null);
  const parts = MONTHS.filter((_, m) => { const row = byMonth.get(`${year}-${String(m + 1).padStart(2, '0')}`); return row && !row.complete; });
  const monthOption = useMemo(() => ({
    animation: false, grid: { left: 8, right: 14, top: 26, bottom: 4, containLabel: true },
    tooltip: { ...tooltip, formatter: (items: { dataIndex: number }[]) => { const row = byMonth.get(`${year}-${String(items[0].dataIndex + 1).padStart(2, '0')}`);
      return tipHead(`${MONTHS[items[0].dataIndex]} ${year}`) + tip(SERIES.harmonized, 'On one scale', number(row?.harmonized)) + tip(SERIES.modis, 'MODIS', number(row?.modis)) + tip(SERIES.viirs, 'VIIRS', number(row?.viirs)); } },
    xAxis: { type: 'category', data: SHORT_MONTHS, ...axis, splitLine: { show: false } },
    yAxis: { type: 'value', ...axis, axisLine: { show: false }, axisLabel: { ...axis.axisLabel, formatter: (value: number) => compact(value) } },
    series: [{ type: 'bar', barMaxWidth: 46, data: MONTHS.map((_, m) => byMonth.get(`${year}-${String(m + 1).padStart(2, '0')}`)?.[measure] ?? null), itemStyle: { color: SERIES[measure], borderRadius: [4, 4, 0, 0] },
      label: { show: true, position: 'top', color: INK.normal, fontSize: 11, formatter: (item: { value: number }) => compact(item.value) } }],
  }), [byMonth, year, measure]);

  return <>
    <Panel picture title="Every day of the record" note={view === 'amount' ? `Fire activity ${LABEL[measure]}. One row per year. Click a year to open it below.${measure === 'harmonized' ? ' Since 2012 VIIRS also finds small fires, so more days have a little fire. The totals stay on one scale.' : ''}` : 'The two weeks around each day, against the same two weeks of every other year.'}
      action={<div className="row-controls">{colours}{count}</div>}>
      {days.data?.available ? <DayGrid record={days.data} view={view} unit={UNIT[measure]} picked={year} from={selection.start} until={selection.end} onPick={openYear} /> : <Waiting resource={days} />}
    </Panel>
    {year && days.data?.available && <section className="one-year" aria-label={`The year ${year}`} onTouchStart={event => { const at = event.touches[0]; touch.current = (event.target as Element).closest('input') ? null : [at.clientX, at.clientY]; }}
      onTouchEnd={event => {
        if (!touch.current) return;
        const x = event.changedTouches[0].clientX - touch.current[0], y = event.changedTouches[0].clientY - touch.current[1]; touch.current = null;
        const next = year + (x < 0 ? 1 : -1);
        if (Math.abs(x) > 60 && Math.abs(x) > 2 * Math.abs(y) && years.includes(next)) setYear(next);
      }}>
      <YearBar first={years[years.length - 1]} last={years[0]} year={year} onYear={setYear} />
      <Step at={season} label={`The fire season of ${year}`}><Panel picture title={`The fire season of ${year}`} note={!found.length && seasons.data?.available ? 'This place burns evenly through the year, so it has no season.' : 'Click a month to open it. The light part is the season: from the day a tenth of its fire has happened to the day nine tenths have.'}>
        {found.length && scaled.data?.available ? <YearSeason record={scaled.data} seasons={seasons.data!} year={year} onMonth={openMonth} /> : <Waiting resource={seasons} empty={seasons.data?.available ? 'No part of the year burns faster than the rest.' : 'At least five complete years are needed to find a season.'} />}
      </Panel></Step>
      <Panel picture title={`Every month of ${year}`} note={`Fire activity ${LABEL[measure]}. Click a month to open its days.`} action={count}
        table={{ columns: ['Month', 'One scale', 'MODIS', 'VIIRS'], rows: MONTHS.map((name, m) => { const row = byMonth.get(`${year}-${String(m + 1).padStart(2, '0')}`); return [name, number(row?.harmonized), number(row?.modis), number(row?.viirs)]; }) }}>
        <Chart option={monthOption} height={230} label={`Every month of ${year}`} count={12} onPick={openMonth}
          say={m => `${MONTHS[m]} ${year}: ${number(byMonth.get(`${year}-${String(m + 1).padStart(2, '0')}`)?.[measure])}`} />
        {parts.length > 0 && <p className="after-table">Not every day is known in {parts.join(' and ')}.</p>}
      </Panel>
      {steps.month !== null && <Step at={month} label={`${MONTHS[steps.month]} ${year}`}>
        <Panel picture title={`${MONTHS[steps.month]} ${year}, in detail`} note={`The bars show fire activity ${LABEL[measure]}. Click a day to find it in the calendar below.`} action={<div className="row-controls">{count}
          <span className="month-turn"><button className="icon-button" disabled={steps.month === 0} onClick={() => onSteps({ ...steps, year, month: steps.month! - 1 })}><Icon name="left" size={18} /><span className="sr-only">Earlier month</span></button>
          <button className="icon-button" disabled={steps.month === 11} onClick={() => onSteps({ ...steps, year, month: steps.month! + 1 })}><Icon name="right" size={18} /><span className="sr-only">Later month</span></button></span></div>}>
          <MonthDays record={days.data} measure={measure} name={NAME[measure]} unit={UNIT[measure]} year={year} month={steps.month} rows={rows} onDay={openInYear} onYear={setYear} selection={selection} frame={frame} outline={outline} skyKey={status.maptiler_key} />
        </Panel></Step>}
      <Step at={boxes} label={`${year}, day by day`}><Panel title={`${year}, day by day`} note={view === 'amount' ? `Fire activity ${LABEL[measure]}. Click a date to open that day in its own tab.` : 'The two weeks around each day, against the same two weeks of every other year. Click a date to open that day in its own tab.'} action={<div className="row-controls">{colours}{count}</div>}>
        <YearCalendar key={year} record={days.data} view={view} unit={UNIT[measure]} year={year} picked={steps.day} from={selection.start} until={selection.end} onOpen={onDay} onPoint={point} />
      </Panel></Step>
    </section>}
  </>;
}

/** A part of the page that a click further up can bring into view. */
function Step({ at, label, children }: { at: RefObject<HTMLDivElement>; label: string; children: ReactNode }) {
  return <div ref={at} className="step" tabIndex={-1} role="group" aria-label={label}>{children}</div>;
}
