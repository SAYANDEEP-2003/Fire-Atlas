import { useEffect, useRef, useState } from 'react';
import type { PageName } from '../pages/types';
import { closeOutside } from '../outside';
import { Icon } from './ui';

/** Each stop opens a page, lights up one thing on it and says what to click there. */
const STOPS: { page: PageName; at: string; title: string; text: string }[] = [
  { page: 'home', at: '.top nav', title: 'The tabs', text: 'Click a tab to open its page. Your place and dates stay the same from one page to the next.' },
  { page: 'home', at: '.ask-start', title: 'Choose where and when', text: 'Pick a country, a month and a year, then click Run Fire Atlas. A region, a day and a time are extra.' },
  { page: 'overview', at: '.controls', title: 'Change the place or the dates', text: 'These boxes are on most pages. Pick a region or a period, and the whole page follows.' },
  { page: 'overview', at: '.scene-strip', title: 'Is this month unusual?', text: 'Each dot is the same month in an earlier year, and the large dot is now. Point at a dot to read its year.' },
  { page: 'overview', at: '.map-switch', title: 'Whose fire the map shows', text: 'Switch between MODIS, VIIRS and both on one scale. The Layers button on the right changes the map to a satellite picture.' },
  { page: 'map', at: '.maplibregl-ctrl-group', title: 'Zoom in for detail', text: 'Click plus, or turn the mouse wheel. The glow becomes a honeycomb and then single hot spots, between rivers, towns, streets and buildings.' },
  { page: 'map', at: '.map-tools', title: 'Draw your own area', text: 'Click Rectangle, then two corners on the map. Shape lets you click any outline. Layers holds the satellite view and the colours.' },
  { page: 'map', at: '.timeline', title: 'Watch a year go by', text: 'Click the play button, or click one month. All months share the same colours, so they can be compared.' },
  { page: 'calendar', at: 'main .panel', title: 'Every day of the record', text: 'Click any year in this chart. Its fire season, months and days open below.' },
  { page: 'calendar', at: '.year-bar', title: 'Go to another year', text: 'Drag the slider, or type a year. Then click a month to open its report, and click a date to open its own tab.' },
  { page: 'day', at: '.calendar-tab', title: 'The tab of a date', text: 'It slides out of Calendar when you click a date. Open any other tab, and it slides back in.' },
  { page: 'day', at: '.day-rating', title: 'The rating of the day', text: 'Read it first, then scroll down for the map, the weather, the likely reason and the news. The arrows above go to the next day.' },
  { page: 'compare', at: '.side-picks', title: 'Two things side by side', text: 'Choose two months, years, dates or places. Both sides show MODIS, VIIRS and one scale.' },
  { page: 'scale', at: '.sat-choice', title: 'The four satellites', text: 'Click Terra, Aqua, Suomi NPP or NOAA-20 to see what each one adds and how it was brought onto one scale.' },
  { page: 'downloads', at: '.files', title: 'Take it with you', text: 'Click a file to save it. The region report is an illustrated PDF of your place.' },
];

/** A walk through the pages. It moves only when the reader presses a button, and the thing it points at can be clicked. */
export default function Tour({ open, showDay, lastDay, onClose }: { open: (page: PageName) => void; showDay: (iso: string) => void; lastDay: string; onClose: () => void }) {
  const [step, setStep] = useState(0);
  const card = useRef<HTMLElement>(null), ring = useRef<HTMLDivElement>(null);
  const stop = STOPS[step];
  useEffect(() => {
    const here = window.location.hash.replace(/^#/, '').split('?')[0] || 'home';
    if (here !== stop.page) { if (stop.page === 'day') showDay(lastDay); else open(stop.page); }
    card.current?.focus({ preventScroll: true });
    let frame = 0, found: Element | null = null, moved = false; const begin = performance.now();
    const still = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
    const follow = () => {
      frame = requestAnimationFrame(follow);
      if (!found?.isConnected) { found = document.querySelector(stop.at); moved = false; }
      if (!found) { ring.current!.style.opacity = '0'; return; }
      // The page may still be loading and growing, so the first look comes a moment later.
      if (!moved && performance.now() - begin > 260) { moved = true; found.scrollIntoView({ block: 'center', behavior: still ? 'auto' : 'smooth' }); }
      const box = found.getBoundingClientRect(), gap = 8, look = ring.current!.style;
      look.opacity = '1'; look.transform = `translate(${box.left - gap}px, ${box.top - gap}px)`; look.width = `${box.width + gap * 2}px`; look.height = `${box.height + gap * 2}px`;
      // The card stands at the other end of the screen from the thing it speaks of.
      card.current?.classList.toggle('is-high', box.top + box.height / 2 > window.innerHeight * .56 && box.height < window.innerHeight * .7);
    };
    frame = requestAnimationFrame(follow);
    return () => cancelAnimationFrame(frame);
  }, [stop, open, showDay, lastDay]);
  useEffect(() => {
    // A tap on the dark part leaves the tour. The thing it points at can still be pressed.
    return closeOutside(place => Boolean(card.current?.contains(place) || document.querySelector(stop.at)?.contains(place)), onClose);
  }, [onClose, stop]);
  return <><div className="tour-ring" ref={ring} aria-hidden="true" />
    <section className="tour" ref={card} tabIndex={-1} role="dialog" aria-label="Guided tour" aria-describedby="tour-text">
      <header><h2>{stop.title}</h2><button className="icon-button" onClick={onClose} title="Leave the tour"><Icon name="close" size={16} /><span className="sr-only">Leave the tour</span></button></header>
      <p id="tour-text">{stop.text}</p>
      <footer><span>{step + 1} of {STOPS.length}</span>
        {step > 0 && <button className="button quiet small" onClick={() => setStep(step - 1)}>Back</button>}
        <button className="button small" onClick={() => step + 1 < STOPS.length ? setStep(step + 1) : onClose()}>{step + 1 < STOPS.length ? 'Next' : 'Finish'}</button></footer>
    </section></>;
}
