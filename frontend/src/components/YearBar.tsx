import { useEffect, useState } from 'react';
import { Icon } from './ui';

/** Chooses one year: slide it, type it, or step with the arrows. The slider and the box always hold the same year. */
export default function YearBar({ first, last, year, onYear }: { first: number; last: number; year: number; onYear: (year: number) => void }) {
  const [typed, setTyped] = useState(String(year));
  const [mistake, setMistake] = useState('');
  useEffect(() => { setTyped(String(year)); setMistake(''); }, [year]);
  const take = (text: string) => {
    const clean = text.replace(/\D/g, '').slice(0, 4);
    setTyped(clean);
    const wanted = Number(clean);
    if (clean.length < 4) return setMistake('');
    if (wanted < first || wanted > last) return setMistake(`The record runs from ${first} to ${last}. Still showing ${year}.`);
    setMistake(''); onYear(wanted);
  };
  const leave = () => { if (typed.length < 4) { setTyped(String(year)); setMistake(''); } };
  const marks = Array.from({ length: last - first + 1 }, (_, i) => first + i).filter(item => item === first || (item % 5 === 0 && item - first > 2 && last - item > 2) || item === last);
  return <div className="year-bar"><div className="year-row">
    <label className="year-box"><span>Year</span><input inputMode="numeric" autoComplete="off" maxLength={4} value={typed} aria-invalid={Boolean(mistake)} aria-describedby="year-says" onChange={event => take(event.target.value)} onFocus={event => event.target.select()} onBlur={leave} /></label>
    <button className="icon-button" disabled={year <= first} onClick={() => onYear(year - 1)}><Icon name="left" size={18} /><span className="sr-only">Earlier year</span></button>
    <div className="year-slide">
      <input type="range" aria-label="Slide to change the year" min={first} max={last} step={1} value={year} style={{ '--at': `${(year - first) / Math.max(1, last - first) * 100}%` } as React.CSSProperties} onChange={event => onYear(Number(event.target.value))} />
      <div aria-hidden="true">{marks.map(item => <span key={item} style={{ left: `${(item - first) / Math.max(1, last - first) * 100}%` }}>{item}</span>)}</div>
    </div>
    <button className="icon-button" disabled={year >= last} onClick={() => onYear(year + 1)}><Icon name="right" size={18} /><span className="sr-only">Later year</span></button>
    </div>
    <p id="year-says" role="status" className={mistake ? 'is-error' : ''}>{mistake || 'Slide, type a year, or swipe sideways on a phone. Everything below follows.'}</p>
  </div>;
}
