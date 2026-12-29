import { useEffect, useRef, useState, type ReactNode } from 'react';
import { day as dayName } from '../format';
import { Icon } from './ui';

const CLOSING = 320;

/** The calendar's tab with the tab of one day behind it. The day slides out, and slides back in when its page is left. */
export default function DayTab({ day, children, onOpen, onClose }: { day: string | null; children: ReactNode; onOpen: () => void; onClose: () => void }) {
  const [kept, setKept] = useState<string | null>(null);
  const [out, setOut] = useState(false);
  const tab = useRef<HTMLSpanElement>(null);
  useEffect(() => {
    if (!day) {
      setOut(false);
      const timer = setTimeout(() => setKept(null), window.matchMedia('(prefers-reduced-motion: reduce)').matches ? 0 : CLOSING);
      return () => clearTimeout(timer);
    }
    setKept(day);
    // The tab has to be on the page, still closed, before it can slide. A day picked while the last one closes turns it round halfway.
    const start = setTimeout(() => setOut(true), 30);
    // Where the row of tabs scrolls, bring the new tab into view beside the calendar.
    const show = setTimeout(() => {
      const row = tab.current?.closest('nav'), own = tab.current?.parentElement;
      if (row && own && row.scrollWidth > row.clientWidth) row.scrollTo({ left: Math.max(0, Math.min(own.offsetLeft - 8, own.offsetLeft + own.offsetWidth - row.clientWidth + 12)) });
    }, CLOSING + 60);
    return () => { clearTimeout(start); clearTimeout(show); };
  }, [day]);
  const shown = day ?? kept, leaving = !day && Boolean(kept);
  return <span className={`calendar-tab ${leaving ? 'is-swallowing' : ''}`}>{children}
    {shown && <span ref={tab} className={`day-tab ${out && day ? 'is-out' : ''}`} aria-hidden={leaving || undefined}><span className="day-tab-clip"><span className="day-tab-body">
      <button aria-current={day ? 'page' : undefined} tabIndex={leaving ? -1 : undefined} onClick={leaving ? undefined : onOpen}>{dayName(shown)}</button>
      <button className="day-tab-close" tabIndex={leaving ? -1 : undefined} onClick={leaving ? undefined : onClose}><Icon name="close" size={13} /><span className="sr-only">Close {dayName(shown)}</span></button>
    </span></span></span>}
  </span>;
}
