import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { readAddress, writeAddress } from './address';
import { askAhead, link, useApi, type Bounds, type Selection, type Shapes, type Status } from './api';
import Controls, { dateChoices, type Extent } from './components/Controls';
import DayTab from './components/DayTab';
import Empty from './components/Empty';
import Tour from './components/Tour';
import HomePage from './home/HomePage';
import { missing, noAnswers, toClock, toSelection, type Answers } from './home/StartForm';
import { Icon, Shown } from './components/ui';
import { day, longDay } from './format';
import { allOf, dayNeeds, overviewNeeds } from './needs';
import CalendarPage from './pages/CalendarPage';
import ComparePage from './pages/ComparePage';
import DayPage from './pages/DayPage';
import DownloadsPage from './pages/DownloadsPage';
import MapPage from './pages/MapPage';
import Overview from './pages/Overview';
import ScalePage from './pages/ScalePage';
import type { PageName, PageProps, Steps } from './pages/types';
import { countryMap, useLoading } from './loading';
import { holds, middleOf } from './middle';
import { areaOf, inDrawing, inRegion, isDrawn, sameOutline, samePlace, type Outline, type Sketch } from './place';
import { clockName, minutesOf, ownZone, zoneName } from './zone';

const PAGES: { id: PageName; label: string; short: string }[] = [
  { id: 'home', label: 'Fire Atlas', short: 'Home' }, { id: 'overview', label: 'Overview', short: 'Overview' }, { id: 'map', label: 'Fire map', short: 'Map' },
  { id: 'calendar', label: 'Burning calendar', short: 'Calendar' }, { id: 'compare', label: 'Compare', short: 'Compare' },
  { id: 'scale', label: 'One scale for two sensors', short: 'One scale' }, { id: 'downloads', label: 'Downloads', short: 'Downloads' },
];

interface Progress { percent: number; doing: string; whole?: boolean }
/** The country that the page opens on, when it is stored. */
const HOME = 'IND';
const stepsOf = (iso: string | null): Steps => ({ year: iso ? Number(iso.slice(0, 4)) : null, month: iso ? Number(iso.slice(5, 7)) - 1 : null, day: iso });

export default function App() {
  const [page, setPage] = useState<PageName>(() => readAddress(window.location.hash).page);
  const [tick, setTick] = useState(0);
  const [version, setVersion] = useState(0);
  const [wanted, setWanted] = useState<Selection | null>(() => readAddress(window.location.hash).selection);
  const [openDay, setOpenDay] = useState<string | null>(() => readAddress(window.location.hash).day ?? null);
  const [steps, setSteps] = useState<Steps>(() => stepsOf(openDay));
  const [cameBack, setCameBack] = useState(false);
  const before = useRef(page);
  const [touring, setTouring] = useState(false);
  const [copied, setCopied] = useState(false);
  const [answers, setAnswers] = useState<Answers>(() => noAnswers(ownZone()));
  const [ran, setRan] = useState<Answers | null>(null);
  const { data: status, error } = useApi<Status>(link('/status'), tick);
  const busy = useLoading();
  const running = status?.import?.running ?? false;
  const loading = useApi<{ progress: Progress | null }>(status?.whole_world || status?.public ? link('/progress') : null, tick).data?.progress;
  // The note goes by itself: while the old years arrive, an open page looks again every few minutes.
  const arriving = Boolean(loading && !(loading.whole ?? loading.percent >= 100) && !status?.synthetic);
  useEffect(() => {
    if (!arriving) return;
    const timer = setInterval(() => { if (!document.hidden) setTick(value => value + 1); }, 4 * 60_000);
    return () => clearInterval(timer);
  }, [arriving]);

  useEffect(() => { if ('scrollRestoration' in window.history) window.history.scrollRestoration = 'manual'; }, []);
  useEffect(() => {
    const follow = () => {
      const place = readAddress(window.location.hash);
      setCameBack(before.current === 'day' && place.page === 'calendar');
      before.current = place.page;
      setPage(place.page);
      // The tab of a day lives only as long as its page is open.
      setOpenDay(place.page === 'day' ? place.day! : null);
      if (place.page === 'day') setSteps(stepsOf(place.day!));
      if (place.selection) setWanted(place.selection);
      window.scrollTo(0, 0);
    };
    window.addEventListener('hashchange', follow);
    return () => window.removeEventListener('hashchange', follow);
  }, []);
  // On a narrow screen the row of tabs scrolls sideways, so the open tab moves into view.
  useEffect(() => { const row = document.querySelector<HTMLElement>('.top nav'), tab = row?.querySelector<HTMLElement>('[aria-current]'); if (row && tab && row.scrollWidth > row.clientWidth) row.scrollTo({ left: tab.offsetLeft - (row.clientWidth - tab.offsetWidth) / 2, behavior: 'smooth' }); }, [page, openDay]);
  useEffect(() => {
    if (!running) return;
    const timer = setInterval(() => setTick(value => value + 1), 1500);
    return () => { clearInterval(timer); setVersion(value => value + 1); setWanted(null); };
  }, [running]);
  const open = useCallback((next: PageName) => { window.location.hash = next; }, []);
  const showDay = useCallback((iso: string) => { window.location.hash = `day?day=${iso}`; }, []);
  const leaveTour = useCallback(() => setTouring(false), []);

  const extent = useMemo<Extent | null>(() => {
    if (!status?.regions.length) return null;
    const area = wanted ? areaOf(wanted) : null, chosen = area ? status.regions.filter(region => region.code === area) : status.regions;
    const sensors = (chosen.length ? chosen : status.regions).flatMap(region => Object.values(region.sensors));
    if (!sensors.length) return null;
    return { first: sensors.map(item => item!.first).sort()[0], last: sensors.map(item => item!.last).sort().reverse()[0] };
  }, [status, wanted?.region, wanted?.home]);
  const selection = useMemo<Selection | null>(() => {
    if (!extent || !status) return null;
    const known = wanted && (!wanted.region || status.regions.some(region => region.code === wanted.region));
    if (known) return { ...wanted, start: wanted.start < extent.first ? extent.first : wanted.start, end: wanted.end > extent.last ? extent.last : wanted.end };
    const [latest] = dateChoices(extent);
    return { region: (status.regions.find(region => region.code === HOME) ?? status.regions[0]).code, start: latest.start, end: latest.end };
  }, [extent, status, wanted]);

  // Keep the address in step, so that it can be bookmarked or shared. This adds nothing to the browser's history.
  const address = selection ? writeAddress({ page, selection, day: openDay }) : writeAddress({ page, selection: null, day: openDay });
  useEffect(() => { if (selection && window.location.hash !== address) try { window.history.replaceState(null, '', address); } catch { /* some frames do not let a page change its address */ } }, [address, selection]);
  const copy = async () => {
    try { await navigator.clipboard.writeText(window.location.href); setCopied(true); setTimeout(() => setCopied(false), 1800); } catch { /* the address bar holds the same link */ }
  };

  // The drawn area stays on offer in the list of regions until it is removed or another one is drawn.
  const [sketch, setSketch] = useState<Sketch | null>(null);
  useEffect(() => { if (selection && isDrawn(selection) && !sameOutline(selection, sketch)) setSketch({ bbox: selection.bbox, polygon: selection.polygon, home: selection.home }); }, [selection, sketch]);
  const latest = useRef(selection); latest.current = selection;
  const draw = useCallback(async (shape: Outline) => {
    const ring = shape.polygon ?? (shape.bbox && [[shape.bbox[0], shape.bbox[1]], [shape.bbox[2], shape.bbox[1]], [shape.bbox[2], shape.bbox[3]], [shape.bbox[0], shape.bbox[3]]] as [number, number][]);
    // The area lies in the country at its middle. Over the sea it keeps the country that was chosen before.
    const land = ring ? await countryMap().catch(() => null) : null, middle = ring && middleOf([ring]), found = middle && land?.features.find(item => holds(item.geometry.coordinates.map(part => part[0]), middle))?.properties.code;
    const now = latest.current; if (now) setWanted(inDrawing(now, shape, status?.regions.some(region => region.code === found) ? found! : areaOf(now)));
  }, [status]);
  const removeDrawing = useCallback(() => { const now = latest.current; if (now && isDrawn(now)) setWanted(inRegion(now, '')); setSketch(null); }, []);
  // Other dates open their own year in the calendar, and their month when they lie in one.
  const dates = selection ? `${selection.start} ${selection.end}` : '', datesBefore = useRef('');
  useEffect(() => {
    if (!dates) return;
    const [start, end] = dates.split(' ');
    if (datesBefore.current && page !== 'day') setSteps({ year: Number(end.slice(0, 4)), month: start.slice(0, 7) === end.slice(0, 7) ? Number(end.slice(5, 7)) - 1 : null, day: start === end ? end : null });
    datesBefore.current = dates;
  }, [dates]);

  // The states of the chosen country, and those of the country that is being picked on the Home page.
  const area = selection ? areaOf(selection) : null;
  const shapes = useApi<Shapes>(area ? link('/shapes', `region=${area}`) : null), asked = useApi<Shapes>(answers.country && answers.country !== area ? link('/shapes', `region=${answers.country}`) : null);
  const states = useMemo(() => shapes.data?.states.map(state => state.name) ?? [], [shapes.data]), askStates = useMemo(() => (answers.country === area ? shapes : asked).data?.states.map(state => state.name) ?? [], [answers.country, area, shapes.data, asked.data]);
  const drawn = Boolean(selection && isDrawn(selection));
  const outline = useMemo(() => (!drawn && selection?.state && shapes.data?.states.find(state => state.name === selection.state)?.rings) || null, [drawn, selection?.state, shapes.data]);
  const frame = useMemo<Bounds | null>(() => {
    if (!selection) return null;
    const points = selection.polygon ?? (outline ? outline.flat() : null);
    if (points) { const xs = points.map(point => point[0]), ys = points.map(point => point[1]); return [Math.min(...xs), Math.min(...ys), Math.max(...xs), Math.max(...ys)]; }
    return selection.bbox ?? status?.regions.find(region => region.code === selection.region)?.bbox ?? null;
  }, [selection?.polygon, selection?.bbox, selection?.region, outline, status]);
  const clock = useMemo(() => toClock(ran ?? answers), [ran, answers]);
  // As soon as the place and the dates are named, their figures are on the way, before Run is pressed.
  useEffect(() => {
    if (page !== 'home' || !status || !extent || !answers.country) return;
    const timer = setTimeout(() => {
      const next = toSelection(answers, status.regions, extent), last = status.regions.flatMap(region => Object.values(region.sensors).map(item => item!.last)).sort().reverse()[0];
      const { history, seasons } = overviewNeeds(next, last), { one } = dayNeeds(next, next.end);
      askAhead(missing(answers).length ? [history, seasons, one] : allOf(overviewNeeds(next, last), next.start === next.end ? dayNeeds(next, next.start) : {}), version);
    }, 250);
    return () => clearTimeout(timer);
  }, [page, answers, status, extent, version]);
  // The new place and dates travel in the address, together with the page.
  const run = () => { if (!status || !extent) return; setRan(answers); window.location.hash = writeAddress({ page: 'overview', selection: toSelection(answers, status.regions, extent) }); };
  const chosen = ran && status && extent && selection ? toSelection(ran, status.regions, extent) : null;
  const stillChosen = Boolean(chosen && selection && chosen.start === selection.start && chosen.end === selection.end && samePlace(chosen, selection));
  const changeChoice = () => { open('home'); setTimeout(() => document.querySelector('.home-ask')?.scrollIntoView({ block: 'center' }), 120); };
  const title = page === 'day' ? longDay(openDay!) : PAGES.find(item => item.id === page)!.label;
  const shown = useMemo(() => {
    const country = selection?.region ? status?.regions.find(region => region.code === selection.region)?.name ?? '' : status?.whole_world ? 'The whole world' : 'All imported countries';
    return { place: !selection ? '' : selection.polygon ? 'Drawn area' : selection.bbox ? `Longitude ${selection.bbox[0]} to ${selection.bbox[2]}, latitude ${selection.bbox[1]} to ${selection.bbox[3]}` : selection.state ? `${selection.state}, ${country}` : country, made_up: Boolean(status?.synthetic) };
  }, [selection, status]);
  const props: PageProps | null = status && selection ? { selection, setSelection: setWanted, status, regions: status.regions, version, open, states, clock, outline, frame, sketch, draw: shape => void draw(shape), removeDrawing } : null;
  return <div className="shell">
    {busy && <div className="loading-line" role="status"><span className="sr-only">Loading</span></div>}
    <a className="skip" href="#main" onClick={event => { event.preventDefault(); document.getElementById('main')?.focus(); }}>Skip to the content</a>
    <header className="top">
      <button className="brand" onClick={() => open('home')}><span>Fire Atlas</span></button>
      <nav aria-label="Pages">{PAGES.map(item => {
        const button = <button key={item.id} aria-current={item.id === page ? 'page' : undefined} onClick={() => open(item.id)}>{item.short}</button>;
        return item.id === 'calendar' ? <DayTab key={item.id} day={page === 'day' ? openDay : null} onOpen={() => showDay(openDay!)} onClose={() => open('calendar')}>{button}</DayTab> : button;
      })}</nav>
      {props && <div className="top-actions">
        <button className="button quiet small" onClick={() => void copy()} title="Copy a link to this view"><Icon name="link" size={15} /><span>{copied ? 'Copied' : 'Copy link'}</span></button></div>}
    </header>
    <Shown.Provider value={shown}><main id="main" tabIndex={-1} className={props ? `is-${page}` : ''}>
      {loading && arriving && page !== 'home' && <div className="demo-bar" role="status"><b>The record is still loading: {loading.percent}%.</b> The newest years come first, so older dates are not here yet. <a href="/progress">See how far it is</a></div>}
      {status?.synthetic && page !== 'home' && <div className="demo-bar" role="status"><b>Made-up data.</b> These fires are invented and are not NASA observations.</div>}
      {error && <div className="notice is-error" role="alert">{error}<button className="button small" onClick={() => setTick(value => value + 1)}>Try again</button></div>}
      {!status && !error && <div className="waiting" role="status">Loading…</div>}
      {status && !props && <Empty isPublic={Boolean(status.public)} />}
      {props && page === 'home' && extent && <HomePage {...props} extent={extent} answers={answers} onAnswers={setAnswers} states={askStates} onRun={run} onTour={() => setTouring(true)} />}
      {props && page !== 'home' && <>
        <header className="page-head">{page === 'overview' ? <span /> : <h1>{title}</h1>}
          {page !== 'scale' && page !== 'compare' && page !== 'day' && extent && <Controls states={states} everywhere={status?.whole_world} regions={props.regions} selection={props.selection} extent={extent} sketch={sketch}
            fixedArea={page === 'calendar' || page === 'downloads'} fixedDates={page === 'downloads'} onChange={setWanted} onRemove={removeDrawing} />}</header>
        {page === 'overview' && stillChosen && ran && <div className="chosen" role="status"><b>You chose</b><span>{ran.state ? `${ran.state}, ` : ''}{props.regions.find(region => region.code === selection!.region)?.name}</span><span>{selection!.start === selection!.end ? day(selection!.start) : `${day(selection!.start)} to ${day(selection!.end)}`}</span>{ran.time && <span>{clockName(minutesOf(ran.time))}, {zoneName(ran.zone)} time</span>}
          <button className="link" onClick={changeChoice}>Change</button>{selection!.start === selection!.end && <button className="button small" onClick={() => showDay(selection!.start)}>Open that day</button>}</div>}
        {page === 'overview' && <Overview {...props} />}
        {page === 'map' && <MapPage {...props} />}
        {page === 'calendar' && <CalendarPage {...props} steps={steps} onSteps={setSteps} onDay={showDay} cameBack={cameBack} />}
        {page === 'day' && openDay && <DayPage {...props} day={openDay} />}
        {page === 'compare' && <ComparePage {...props} />}
        {page === 'scale' && <ScalePage {...props} />}
        {page === 'downloads' && <DownloadsPage {...props} />}
      </>}
    </main></Shown.Provider>
    {touring && props && <Tour open={open} showDay={showDay} lastDay={extent!.last} onClose={leaveTour} />}
    <footer className="foot">
      <p>{extent && !status?.synthetic ? `NASA FIRMS hot spots up to ${day(extent.last)}. ` : ''}A detection is a satellite observation, not a separate fire. Country outlines from Natural Earth.</p>
      <div className="foot-team"><img src="/beyond-gravity.svg" alt="Beyond Gravity" width={56} height={73} loading="lazy" />
        <p>Fire data: NASA FIRMS.<br />Created at the NASA Space Apps Challenge 2026 hackathon by Team Beyond Gravity.<br />Website design and development © 2026 Developers of Team Beyond Gravity. All rights reserved.</p></div>
    </footer>
  </div>;
}
