import { useEffect, useMemo, useRef, useState, type ReactNode } from 'react';
import { areaQuery, link, useApi, type DayRecord } from '../api';
import type { Extent } from '../components/Controls';
import { Icon } from '../components/ui';
import { addDays, day, number } from '../format';
import type { PageName, PageProps } from '../pages/types';
import StartForm, { missing, type Answers } from './StartForm';
import { countryMap, file } from '../loading';
import { SCENES, buildWorld, clamp, drawStage, ease, fineLines, type Fine, type Ring, type World } from './scenes';

/** How long each scene stands, in screen heights. The last one, with every day of the record, takes its time. */
const LONG = [1, 1.25, 1.5, 1.6, 1.6, 2.4];
/** A small word beside the globe, whose hot spots are placed at random and show no real fire. Empty, as Boss asked; write 'Illustration' here to show one. */
const GLOBE_LABEL: string = '';
const START = LONG.map((_, i) => LONG.slice(0, i).reduce((a, b) => a + b, 0)), WHOLE = LONG.reduce((a, b) => a + b, 0);
/** Some apps make a page's frame as tall as the page. Then nothing scrolls inside it, so Home stands still and shows every scene's words. */
const endless = () => window.innerHeight > Math.max(1200, (window.screen?.height || 0) * 1.7);
const still = () => window.matchMedia('(prefers-reduced-motion: reduce)').matches || endless();
const EMPTY: World = { rings: [], lakes: [], rivers: [], days: [], first: 0, last: 0, blank: [] };

const FINDS: { page: PageName; title: string; text: string; art: ReactNode }[] = [
  { page: 'overview', title: 'Overview', text: 'One sentence first: does this month have more fire than usual, or less?', art: <>{Array.from({ length: 13 }, (_, i) => <circle key={i} cx={14 + i * 14.500} cy={52 - [6, 14, 2, 22, 10, 26, 18, 8, 28, 16, 4, 20, 12][i]} r={i === 9 ? 8 : 3.500} fill={i === 9 ? '#e8692a' : '#5d7a93'} />)}<path d="M6 66h188" stroke="#3d5a73" /></> },
  { page: 'map', title: 'Map', text: 'Soft colour from far away, then a honeycomb, then every single hot spot.', art: <>{Array.from({ length: 27 }, (_, i) => { const x = 26 + (i % 9) * 18.500 + (Math.floor(i / 9) % 2) * 9.250, y = 22 + Math.floor(i / 9) * 16, heat = Math.max(.12, 1 - Math.hypot(x - 118, y - 36) / 74); return <path key={i} d={`M${x} ${y - 10}l8.700 5v10l-8.700 5l-8.700-5v-10z`} fill="#f07a35" fillOpacity={heat} />; })}</> },
  { page: 'calendar', title: 'Calendar', text: 'Every day since the record began. Click a year, a month and a date.', art: <>{Array.from({ length: 60 }, (_, i) => <rect key={i} x={8 + (i % 15) * 12.500} y={8 + Math.floor(i / 15) * 15} width="10.500" height="12.500" rx="2.500" fill={['#3a1c1d', '#6b2820', '#a63c1f', '#dc5f24', '#f79a42', '#ffe3a0'][Math.min(5, Math.max(0, Math.round(5 - Math.abs((i % 15) - 7) * .75 + (i * 7 % 3) - 1)))]} />)}</> },
  { page: 'compare', title: 'Compare', text: 'Two months, years, dates or places side by side, for MODIS, VIIRS and one scale.', art: <>{[34, 50, 26, 44, 58, 30].map((tall, i) => <rect key={i} x={22 + i * 27 + (i % 2 ? -6 : 0)} y={70 - tall} width="17" height={tall} rx="3" fill={i % 2 ? '#9fb4c7' : ['#e8692a', '', '#8f8bff', '', '#1fa98f'][i]} />)}</> },
  { page: 'scale', title: 'One scale', text: 'How the satellites were brought together, and how far to trust the result.', art: <><path d="M8 58C40 50 52 20 84 26s50 26 108-10" fill="none" stroke="#1fa98f" strokeWidth="3" /><path d="M8 62C40 58 56 40 86 44s50 14 106-2" fill="none" stroke="#8f8bff" strokeWidth="3" /><path d="M8 66C40 62 56 46 86 50s50 12 106-3" fill="none" stroke="#e8692a" strokeWidth="3" /></> },
  { page: 'downloads', title: 'Downloads', text: 'Tables of every number, and an illustrated report of your region as a PDF.', art: <><rect x="66" y="6" width="54" height="66" rx="5" fill="#f3efe6" /><rect x="74" y="15" width="38" height="24" rx="3" fill="#1d2433" /><path d="M74 47h38M74 54h38M74 61h24" stroke="#b9ab94" strokeWidth="3" /><path d="M146 22v28m-11-10 11 11 11-11" fill="none" stroke="#e8692a" strokeWidth="4" strokeLinecap="round" strokeLinejoin="round" /></> },
];

/** Counts up to a number once it comes into view. */
function Grow({ to }: { to: number }) {
  const [shown, setShown] = useState(to), box = useRef<HTMLElement>(null);
  useEffect(() => {
    if (still() || typeof IntersectionObserver === 'undefined') return setShown(to);
    let frame = 0;
    const watch = new IntersectionObserver(([entry]) => {
      if (!entry.isIntersecting) return;
      watch.disconnect(); const begin = performance.now();
      const step = (now: number) => { const t = clamp((now - begin) / 1300); setShown(Math.round(to * (1 - (1 - t) ** 4))); if (t < 1) frame = requestAnimationFrame(step); };
      frame = requestAnimationFrame(step);
    }, { threshold: .4 });
    watch.observe(box.current!);
    return () => { watch.disconnect(); cancelAnimationFrame(frame); };
  }, [to]);
  return <strong ref={box}>{number(shown)}</strong>;
}

export default function HomePage({ selection, regions, status, version, open, extent, answers, onAnswers, states, onRun, onTour }: PageProps & {
  extent: Extent; answers: Answers; onAnswers: (answers: Answers) => void; states: string[]; onRun: () => void; onTour: () => void;
}) {
  const place = areaQuery({ ...selection, state: undefined, bbox: undefined, polygon: undefined, region: selection.region ?? regions[0].code }, false);
  const days = useApi<DayRecord>(link('/days', `${place}&measure=harmonized`), version);
  const countries = useApi<{ code: string; name: string }[]>(link('/countries'), version);
  const [outlines, setOutlines] = useState<Ring[]>([]);
  useEffect(() => { let wanted = true; countryMap().then(map => { if (wanted) setOutlines(map.features.flatMap(item => item.geometry.coordinates.map(polygon => polygon[0]))); }).catch(() => undefined); return () => { wanted = false; }; }, []);
  const begin = status.records.map(record => record.first).sort()[0];
  const world = useMemo(() => outlines.length ? buildWorld(outlines, days.data?.available ? days.data : null, begin) : EMPTY, [outlines, days.data, begin]);
  // The page opens with simple outlines. The fine ones take their place a moment later.
  const [fine, setFine] = useState<ReturnType<typeof fineLines> | null>(null);
  useEffect(() => { let wanted = true; const timer = setTimeout(() => file<Fine>('/globe.json', true).then(got => { if (wanted) setFine(fineLines(got)); }).catch(() => undefined), 700); return () => { wanted = false; clearTimeout(timer); }; }, []);
  const best = useMemo(() => fine ? { ...world, ...fine } : world, [world, fine]);
  const held = useRef(world), simple = useRef(world); held.current = best; simple.current = world;

  const page = useRef<HTMLDivElement>(null), film = useRef<HTMLDivElement>(null), canvas = useRef<HTMLCanvasElement>(null), ring = useRef<SVGCircleElement>(null), ask = useRef<HTMLDivElement>(null), mark = useRef<HTMLElement>(null);
  const [alarm, setAlarm] = useState(false), [quiet] = useState(still);
  const gaps = missing(answers).length, ready = useRef(gaps); ready.current = gaps;
  const run = useRef(onRun); run.current = onRun;
  const leaving = useRef(false);
  /** Fades out and opens Overview. The rest of a long swipe is caught, so that it does not run on down the next page. */
  const leave = () => {
    if (leaving.current) return;
    leaving.current = true; page.current?.classList.add('is-leaving');
    const hold = (event: Event) => event.preventDefault();
    window.addEventListener('wheel', hold, { passive: false }); window.addEventListener('touchmove', hold, { passive: false });
    document.documentElement.classList.add('from-home');
    setTimeout(() => run.current(), quiet ? 0 : 300);
    setTimeout(() => { window.removeEventListener('wheel', hold); window.removeEventListener('touchmove', hold); document.documentElement.classList.remove('from-home'); }, 1150);
  };
  const askAgain = () => { setAlarm(true); ask.current?.scrollIntoView({ behavior: quiet ? 'auto' : 'smooth', block: 'center' }); };
  const go = () => ready.current ? askAgain() : leave();

  useEffect(() => {
    const paint = canvas.current!.getContext('2d'); if (!paint) return;
    const phone = window.innerWidth < 820;
    let frame = 0, eased = -1, wide = 0, tall = 0, full = Math.min(window.devicePixelRatio || 1, 3), dense = full, calm = 0, before = 0, armed = false, timer = 0, painted = 0, spent = 0, drawn = 0;
    let stacked: boolean | undefined;
    const size = () => { const told = getComputedStyle(film.current!).getPropertyValue('--stacked').trim(); stacked = told ? told === '1' : undefined; document.documentElement.style.setProperty('--top', `${document.querySelector<HTMLElement>('.top')?.offsetHeight ?? 64}px`); const box = canvas.current!; wide = box.clientWidth; tall = Math.min(box.clientHeight, 2400); dense = Math.min(dense, Math.sqrt(11e6 / Math.max(1, wide * tall))); const [w, h] = [Math.round(wide * dense), Math.round(tall * dense)]; if (box.width !== w || box.height !== h) { box.width = w; box.height = h; } };
    const texts = [...film.current!.querySelectorAll<HTMLElement>('.film-text')], marks = [...film.current!.querySelectorAll<HTMLElement>('[data-day]')];
    const step = (now: number) => {
      frame = requestAnimationFrame(step);
      if (!wide || !tall) { size(); if (!wide || !tall) return; }
      const room = Math.max(1, quiet ? window.innerHeight : film.current!.offsetHeight / (WHOLE + 1)), down = window.scrollY - film.current!.offsetTop, target = clamp(down / room, 0, WHOLE);
      eased = eased < 0 || quiet ? target : eased + (target - eased) * .14;
      if (Math.abs(target - eased) < .0004) eased = target;
      if (down > film.current!.offsetHeight + 40 || document.hidden) return;      // the film is out of sight
      if (quiet && painted > 3 && eased === target && now - painted < 400) return;
      if (phone && now - painted < (calm ? 44 : 24)) return;      // a phone draws 30 pictures a second, which is enough for a slow turn and keeps it cool
      painted = now;
      let scene = SCENES - 1; while (scene && eased < START[scene]) scene--;
      const u = clamp((eased - START[scene]) / LONG[scene]);
      paint.setTransform(dense, 0, 0, dense, 0, 0);
      const began = performance.now(), ball = drawStage(paint, wide, tall, calm > 1 ? simple.current : held.current, quiet ? Math.min(scene, 5) : scene, quiet ? Math.max(.75, scene === 5 ? 1 : .75) : u, quiet ? 4 : now / 1000, stacked);
      // The picture is as sharp as the screen. Only if a device cannot keep up, it draws less often, then with simple outlines, and last with fewer points.
      const gap = Math.min(200, now - before); before = now; spent += Math.max(performance.now() - began, gap - (phone ? 34 : 17) - (calm && phone ? 16 : 0));
      if (++drawn === 40) { if (spent / drawn > 14 && !quiet) { calm++; if (calm > 2 && dense > 1.2) { dense = Math.max(1.2, dense * .8); size(); } } spent = drawn = 0; }
      const onGlobe = scene < 3 || (scene === 3 && u < .1), words = scene < 5 ? GLOBE_LABEL : status.synthetic ? 'Made-up data' : '';
      if (mark.current) {
        if (mark.current.textContent !== words) mark.current.textContent = words;
        const [mx, my] = onGlobe ? [ball.x + ball.r * .74, ball.y + ball.r * .8] : [wide * .97, tall * .95];
        mark.current.style.left = `${Math.min(wide - 96, mx)}px`; mark.current.style.top = `${Math.min(tall - 28, my)}px`;
      }
      if (quiet) return;
      texts.forEach((text, i) => {
        const at = (eased - START[i]) / LONG[i], here = i === 0 ? 1 - ease((at - .45) / .4) : Math.min(ease((at - .12) / .2), i === SCENES - 1 ? 1 : 1 - ease((at - .84) / .16));
        text.style.opacity = String(here); text.style.visibility = here < .01 ? 'hidden' : 'visible'; text.style.transform = `translateY(${((at - .5) * -70).toFixed(1)}px)`; text.style.filter = !phone && here < .98 ? `blur(${((1 - here) * 9).toFixed(1)}px)` : '';
      });
      const part = clamp((u - .1) / .72), total = held.current.days.length, today = scene === SCENES - 1 && total ? held.current.days[Math.min(total - 1, Math.floor(part * total))].day : -1;
      marks.forEach(mark => mark.classList.toggle('is-lit', today >= Number(mark.dataset.day)));
    };
    const scrolled = () => {
      const left = document.documentElement.scrollHeight - window.innerHeight - window.scrollY, runway = window.innerHeight * .55;
      if (left > window.innerHeight * .4) { armed = true; }
      const part = clamp(1 - left / runway);
      if (ring.current) ring.current.style.strokeDashoffset = String(100 - part * 100);
      clearTimeout(timer);
      // The end of the page: on to Overview, when the place and the time are known. Otherwise back to the question.
      if (armed && left < 3 && !leaving.current) timer = window.setTimeout(() => { if (document.documentElement.scrollHeight - window.innerHeight - window.scrollY < 3) { armed = false; go(); } }, 180);
    };
    size(); frame = requestAnimationFrame(step); scrolled();
    const watch = typeof ResizeObserver === 'undefined' ? null : new ResizeObserver(size); watch?.observe(canvas.current!);
    window.addEventListener('resize', size); window.addEventListener('scroll', scrolled, { passive: true });
    return () => { cancelAnimationFrame(frame); clearTimeout(timer); watch?.disconnect(); window.removeEventListener('resize', size); window.removeEventListener('scroll', scrolled); };
  }, []);
  useEffect(() => {
    if (quiet || typeof IntersectionObserver === 'undefined') { page.current!.classList.add('is-quiet'); return; }
    const watch = new IntersectionObserver(entries => entries.forEach(entry => { if (entry.isIntersecting) { entry.target.classList.add('is-in'); watch.unobserve(entry.target); } }), { threshold: .18 });
    page.current!.querySelectorAll('.rise').forEach(item => watch.observe(item));
    return () => watch.disconnect();
  }, []);

  const record = days.data?.available ? days.data : null, known = record ? record.values.findIndex(value => value != null) : -1;
  const firstDay = record && known > 0 ? addDays(record.first, known) : record?.first ?? extent.first;
  // A satellite lights up on its first day in the picture. The text says when its record really begins, also while the older years are still loading.
  const since = (text: string) => String(Date.parse(text < firstDay ? firstDay : text) / 86400000);
  const joined = status.records.filter(record => record.first <= extent.last);
  // A satellite that has ended says so, wherever the page names it. The others go on.
  const ended = joined.filter(record => record.last && record.last < extent.last);
  const land = status.whole_world ? 'the whole world' : regions.length === 1 ? regions[0].name : `${regions.length} countries`;
  return <div className="home" ref={page}>
    <div className={`film ${quiet ? 'is-still' : ''} ${endless() ? 'is-endless' : ''}`} ref={film} style={quiet ? undefined : { height: `${(WHOLE + 1) * 100}vh` }}>
      <div className="film-stage"><canvas ref={canvas} aria-hidden="true" />
        <small className="film-mark" ref={mark}>{GLOBE_LABEL}</small>
        <div className="film-text is-hero"><span>MODIS and VIIRS hot spots, together</span><h1>Fire Atlas</h1><p>Fire seen from space, counted on one scale.</p>
          <div><button className="button" onClick={() => ask.current?.scrollIntoView({ behavior: quiet ? 'auto' : 'smooth', block: 'center' })}>Choose a place and a time</button></div><i aria-hidden="true">Scroll</i></div>
        <div className="film-text"><span>What it is</span><h2>A map and a calendar of fire</h2><p>Fire Atlas shows where it burned, on which day, and whether that was more or less than usual. It holds {land}.</p></div>
        <div className="film-text"><span>How it works, 1</span><h2>Four satellites look for heat</h2><p>Terra and Aqua carry a camera called <b className="is-modis">MODIS</b>. Suomi NPP and NOAA-20 carry a newer one called <b className="is-viirs">VIIRS</b>. Ground that is much hotter than the ground around it is reported as a hot spot.</p>{ended.map(record => <p key={record.satellite} className="film-over"><b>{record.satellite}</b> stopped sending data after {day(record.last).replace(/ /g, '\u00a0')}.</p>)}</div>
        <div className="film-text"><span>How it works, 2</span><h2>One fire, two different counts</h2><p>MODIS sees squares of about 1 km. VIIRS sees much smaller ones, so it reports the same fire many more times. More hot spots do not mean more fire.</p></div>
        <div className="film-text"><span>How it works, 3</span><h2>So everything goes on one scale</h2><p>Fire Atlas compares the days that both cameras saw, place by place and month by month. Then each VIIRS hot spot counts for what it is worth in MODIS hot spots.</p></div>
        <div className="film-text"><span>From when to when</span><h2>Every day from {day(firstDay).replace(/ /g, '\u00a0')} to {day(extent.last).replace(/ /g, '\u00a0')}</h2><p>Each ring is a year, and each light is a day. The brighter it is, the more fire.{firstDay > addDays(begin, 31) && ' The thin lines are older years that are not loaded yet.'}</p>
          <ul>{joined.map(record => <li key={record.satellite} data-day={since(record.first)} className={record.sensor === 'MODIS' ? 'is-modis' : 'is-viirs'}><b>{record.satellite}</b> since {day(record.first)}{record.last && <em>, no data after {day(record.last).replace(/ /g, '\u00a0')}</em>}</li>)}</ul></div>
      </div>
    </div>

    <section className="home-part"><header className="rise"><h2>What you will find</h2><p>Click one to open it.</p></header>
      <div className="finds">{FINDS.map((item, i) => <button key={item.page} className="find rise" style={{ transitionDelay: `${i % 3 * 90}ms` }} onClick={() => open(item.page)}><svg viewBox="0 0 200 80" aria-hidden="true">{item.art}</svg><b>{item.title}</b><span>{item.text}</span></button>)}</div>
    </section>
    <section className="home-part home-facts rise">
      <div><Grow to={days.data?.values.filter(value => value != null).length ?? 0} /><span>days in the record</span></div><div><Grow to={joined.length} /><span>satellites</span></div><div><Grow to={2} /><span>kinds of camera</span></div><div><Grow to={1} /><span>scale for all of them</span></div>
    </section>
    <section className="home-part home-limits rise"><h2>What it cannot tell you</h2><p>A hot spot is heat seen from space. It does not say what burned, or who lit it. Clouds and thick smoke can hide a fire, and a small fire between two passes is never seen.</p></section>

    <section className="home-part home-ask" ref={ask}><header><h2>Where and when?</h2><p>Give a country and at least a month. Fire Atlas opens on what you choose.</p></header>
      <StartForm answers={answers} onChange={next => { onAnswers(next); if (!missing(next).length) setAlarm(false); }} regions={regions} countries={Array.isArray(countries.data) ? countries.data : []} states={states} extent={extent} alarm={alarm} onRun={go} />
      <div className="home-tour"><div><b>New to Fire Atlas?</b><span>The tour explains every page, every button and the flame that answers questions. You can leave it at any time.</span></div><button className="button quiet" onClick={onTour}><Icon name="tour" size={16} />Take the tour</button></div>
    </section>
    <section className="home-end" aria-hidden="true"><svg viewBox="0 0 40 40"><circle cx="20" cy="20" r="15.900" /><circle ref={ring} className="home-ring" cx="20" cy="20" r="15.900" pathLength={100} /><path d="M20 13v13m-6-6 6 6 6-6" /></svg>
      <b>{gaps ? 'Choose a country and a month first' : 'Keep scrolling to open Overview'}</b></section>
  </div>;
}
