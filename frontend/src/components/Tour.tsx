import { useEffect, useRef, useState, type KeyboardEvent } from 'react';
import type { PageName } from '../pages/types';
import { closeOutside, quietly } from '../outside';
import { beginOf, CHAPTERS, STOPS, type Stop } from '../tour';
import { Icon } from './ui';

const LATE = 7000;      // milliseconds until the tour goes on without a thing that is not on this page

function find(stop: Stop): Element | null {
  for (const at of stop.at) {
    const found = at.startsWith('panel:') ? [...document.querySelectorAll('main .panel h2')].find(title => title.textContent?.startsWith(at.slice(6)))?.closest('.panel') : document.querySelector(at);
    if (found && found.getClientRects().length) return found;
  }
  return null;
}
/** Presses the buttons that a stop needs, once each. True when they are as they should be. */
function prepare(stop: Stop, pressed: Set<string>): boolean {
  return (stop.first ?? []).every(([at, wanted]) => {
    const button = document.querySelector<HTMLElement>(at), key = button?.hasAttribute('aria-expanded') ? 'aria-expanded' : 'aria-pressed';
    if (!button) return false;
    if ((button.getAttribute(key) === 'true') === wanted) return true;
    if (!pressed.has(at)) { pressed.add(at); quietly(() => button.click()); }
    return false;
  });
}

/** A walk through the pages. It moves only when the reader presses a button, and the thing it points at can be clicked. */
export default function Tour({ open, showDay, lastDay, onClose }: { open: (page: PageName) => void; showDay: (iso: string) => void; lastDay: string; onClose: () => void }) {
  const [step, setStep] = useState(0);
  const card = useRef<HTMLElement>(null), ring = useRef<HTMLDivElement>(null), row = useRef<HTMLElement>(null);
  const stop = STOPS[step], last = step + 1 === STOPS.length;
  useEffect(() => {
    const here = window.location.hash.replace(/^#/, '').split('?')[0] || 'home';
    if (here !== stop.page) { if (stop.page === 'day') showDay(lastDay); else open(stop.page); }
    card.current?.focus({ preventScroll: true });
    const button = row.current?.querySelector<HTMLElement>('[aria-current]'); if (button && row.current) row.current.scrollLeft = button.offsetLeft - row.current.offsetLeft - 20;
    let frame = 0, found: Element | null = null, moved = false; const begin = performance.now(), pressed = new Set<string>();
    const still = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
    const follow = () => {
      frame = requestAnimationFrame(follow);
      const gone = performance.now() - begin, ready = prepare(stop, pressed) || gone > LATE;
      // The best thing to point at may come a moment after the page, so an earlier choice gives way to it.
      const best = ready ? find(stop) : null;
      if (best !== found) { found = best; moved = false; }
      if (!found) { ring.current!.style.opacity = '0'; return; }
      // The page may still be loading and growing, so the first look comes a moment later.
      if (!moved && gone > 260) { moved = true; found.scrollIntoView({ block: found.getBoundingClientRect().height > window.innerHeight * .7 ? 'start' : 'center', behavior: still ? 'auto' : 'smooth' }); }
      const box = found.getBoundingClientRect(), gap = 8, look = ring.current!.style;
      look.opacity = '1'; look.transform = `translate(${box.left - gap}px, ${box.top - gap}px)`; look.width = `${box.width + gap * 2}px`; look.height = `${box.height + gap * 2}px`;
      // The card stands where it hides the least of the thing it speaks of.
      const own = card.current!.getBoundingClientRect(), wide = window.innerWidth > 820;
      card.current!.classList.toggle('is-high', box.top + box.height / 2 > window.innerHeight * .56 && box.height < window.innerHeight * .7);
      card.current!.classList.toggle('is-left', wide && box.left > window.innerWidth - own.width - 90 && box.right > window.innerWidth * .8);
    };
    frame = requestAnimationFrame(follow);
    return () => cancelAnimationFrame(frame);
  }, [stop, open, showDay, lastDay]);
  useEffect(() => {
    // A tap on the dark part leaves the tour. The thing it points at can still be pressed.
    return closeOutside(place => Boolean(card.current?.contains(place) || find(stop)?.contains(place)), onClose);
  }, [onClose, stop]);
  const keys = (event: KeyboardEvent) => {
    if (event.key === 'ArrowRight' && !last) setStep(step + 1); else if (event.key === 'ArrowLeft' && step > 0) setStep(step - 1); else return;
    event.preventDefault();
  };
  return <><div className="tour-ring" ref={ring} aria-hidden="true" />
    <section className="tour" ref={card} tabIndex={-1} role="dialog" aria-label="Guided tour" aria-describedby="tour-text" onKeyDown={keys}>
      <nav className="tour-parts" aria-label="Parts of the tour" ref={row}>{CHAPTERS.map((chapter, n) =>
        <button key={chapter.name} type="button" aria-current={n === stop.chapter ? 'step' : undefined} className={n < stop.chapter ? 'is-done' : ''} onClick={() => setStep(beginOf(n))}>{chapter.name}</button>)}</nav>
      <header><h2>{stop.title}</h2><button className="icon-button" onClick={onClose} title="Leave the tour"><Icon name="close" size={16} /><span className="sr-only">Leave the tour</span></button></header>
      <p id="tour-text" aria-live="polite">{stop.text}</p>
      <div className="tour-way" aria-hidden="true"><i style={{ width: `${(step + 1) / STOPS.length * 100}%` }} /></div>
      <footer><span>{step + 1} of {STOPS.length}</span>
        {step > 0 && <button className="button quiet small" onClick={() => setStep(step - 1)}>Back</button>}
        <button className="button small" onClick={() => last ? onClose() : setStep(step + 1)}>{last ? 'Finish' : 'Next'}</button></footer>
    </section></>;
}
