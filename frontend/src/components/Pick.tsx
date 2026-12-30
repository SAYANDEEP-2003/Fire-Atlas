import { useEffect, useId, useLayoutEffect, useMemo, useRef, useState, type KeyboardEvent, type ReactNode } from 'react';
import { MONTHS, day } from '../format';
import { fitting, meant, readDate, type Option } from '../pick';
import { Icon } from './ui';

/** Months and years as options. A month is also found by its number. */
export const monthOptions = (closed?: (month: number) => boolean): Option[] => MONTHS.map((label, i) => ({ value: String(i + 1), label, also: `${i + 1} ${String(i + 1).padStart(2, '0')}`, disabled: closed?.(i + 1) }));
export const yearOptions = (years: number[]): Option[] => years.map(year => ({ value: String(year), label: String(year) }));

/** A list in which the reader can type or choose. Typing narrows the list, the arrows move through it, and Enter or a click takes an option. Whatever fits nothing goes back to the last choice. */
export default function Pick({ label, value, options, onChange, read, placeholder, disabled = false, invalid = false, hidden = false, up = false, className = '' }: {
  label: string; value: string; options: Option[]; onChange: (value: string) => void;
  /** Understands typed values that are not in the list, such as 14:35. */
  read?: (typed: string) => Option | null;
  placeholder?: string; disabled?: boolean; invalid?: boolean; className?: string;
  /** The label is only read aloud. */
  hidden?: boolean;
  /** The list always opens upwards. */
  up?: boolean;
}) {
  const id = useId(), [typed, setTyped] = useState<string | null>(null), [open, setOpen] = useState(false), [at, setAt] = useState(0), [above, setAbove] = useState(up);
  const box = useRef<HTMLDivElement>(null), input = useRef<HTMLInputElement>(null), list = useRef<HTMLUListElement>(null);
  const chosen = options.find(option => option.value === value) ?? (value && read ? read(value) : null);
  const shown = useMemo(() => {
    if (!open) return [];
    const found = fitting(options, typed ?? ''), extra = typed ? read?.(typed) : null;
    return extra && !found.some(option => option.value === extra.value) ? [extra, ...found] : found;
  }, [open, typed, options, read]);
  const first = (items: Option[], from = 0) => { const next = items.findIndex((option, i) => i >= from && !option.disabled); return next < 0 ? 0 : next; };
  const show = () => { if (disabled || open) return; setTyped(null); setOpen(true); setAt(Math.max(0, options.findIndex(option => option.value === value))); };
  const hide = () => { setOpen(false); setTyped(null); };
  const take = (option: Option | null | undefined) => { if (!option || option.disabled) return; hide(); if (option.value !== value) onChange(option.value); };
  const write = (text: string) => { setTyped(text); setOpen(true); setAt(first(fitting(options, text))); };
  // The list opens where there is room for it, also when the keyboard of a phone takes half of the screen.
  useLayoutEffect(() => {
    if (!open) return;
    const seen = window.visualViewport;
    const place = () => { const edges = box.current?.getBoundingClientRect(); if (!edges || up) return; const high = seen?.height ?? window.innerHeight, below = high - edges.bottom; setAbove(below < 250 && edges.top > below); };
    place(); seen?.addEventListener('resize', place);
    return () => seen?.removeEventListener('resize', place);
  }, [open, up]);
  useEffect(() => { const item = list.current?.children[at] as HTMLElement | undefined, whole = list.current; if (open && item && whole) { if (item.offsetTop < whole.scrollTop || item.offsetTop + item.offsetHeight > whole.scrollTop + whole.clientHeight) whole.scrollTop = item.offsetTop - whole.clientHeight / 2 + item.offsetHeight / 2; } }, [open, at, typed]);
  const keys = (event: KeyboardEvent) => {
    if (event.key === 'ArrowDown' || event.key === 'ArrowUp') {
      event.preventDefault();
      if (!open) return show();
      const step = event.key === 'ArrowDown' ? 1 : -1; let next = at + step;
      while (shown[next]?.disabled) next += step;
      if (shown[next]) setAt(next);
    } else if (event.key === 'Enter' && open) { event.preventDefault(); take(shown[at]); }
    else if (event.key === 'Escape' && open) { event.preventDefault(); event.stopPropagation(); hide(); }
  };
  // Leaving the field takes what was typed, when it can only mean one option.
  const leave = () => { const only = typed ? read?.(typed) ?? meant(options, typed) : null; if (only) take(only); else hide(); };
  return <div className={`field pick ${className}`} ref={box}>
    <label htmlFor={id} className={hidden ? 'sr-only' : ''}>{label}</label>
    <div className="pick-box">
      <input id={id} ref={input} type="text" role="combobox" autoComplete="off" autoCapitalize="off" spellCheck={false} aria-autocomplete="list" aria-expanded={open} aria-controls={`${id}-list`} aria-activedescendant={open && shown[at] ? `${id}-${at}` : undefined}
        aria-invalid={invalid || undefined} disabled={disabled} placeholder={placeholder} value={typed ?? chosen?.label ?? ''} onChange={event => write(event.target.value)} onFocus={event => { event.target.select(); show(); }} onClick={show} onBlur={leave} onKeyDown={keys} />
      <i aria-hidden="true" onMouseDown={event => { event.preventDefault(); if (open) hide(); else { input.current?.focus(); show(); } }}><svg width="12" height="12" viewBox="0 0 12 12" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round"><path d="M2.500 4.500 6 8l3.500-3.500" /></svg></i>
      {open && <ul id={`${id}-list`} ref={list} role="listbox" aria-label={label} className={above ? 'is-above' : ''} onMouseDown={event => event.preventDefault()}>
        {shown.map((option, i) => <li key={`${option.value} ${option.label}`} id={`${id}-${i}`} role="option" aria-selected={option.value === value} aria-disabled={option.disabled || undefined} className={i === at ? 'is-at' : ''} onMouseMove={() => { if (i !== at && !option.disabled) setAt(i); }} onClick={() => take(option)}>{option.label}</li>)}
        {!shown.length && <li className="is-none">Nothing in the list fits</li>}
      </ul>}
    </div>
  </div>;
}

/** A date that can be typed, or chosen from the calendar behind the button. */
export function DateField({ label, value, first, last, onChange, hidden = false }: { label: string; value: string; first: string; last: string; onChange: (iso: string) => void; hidden?: boolean }) {
  const id = useId(), [typed, setTyped] = useState<string | null>(null), [mistake, setMistake] = useState(''), native = useRef<HTMLInputElement>(null);
  useEffect(() => { setTyped(null); setMistake(''); }, [value]);
  const take = () => {
    if (typed == null) return;
    const iso = readDate(typed);
    if (!iso) return typed.trim() ? setMistake('Write a date like 12 Jun 2026') : (setTyped(null), setMistake(''));
    if (iso < first || iso > last) return setMistake(`Between ${day(first)} and ${day(last)}`);
    setTyped(null); setMistake(''); if (iso !== value) onChange(iso);
  };
  return <div className="field date-field">
    <label htmlFor={id} className={hidden ? 'sr-only' : ''}>{label}</label>
    <div className="pick-box">
      <input id={id} type="text" autoComplete="off" spellCheck={false} aria-invalid={Boolean(mistake) || undefined} aria-describedby={`${id}-says`} value={typed ?? (value ? day(value) : '')} placeholder="12 Jun 2026" onFocus={event => event.target.select()} onChange={event => { setTyped(event.target.value); setMistake(''); }} onBlur={take}
        onKeyDown={event => { if (event.key === 'Enter') { event.preventDefault(); take(); } if (event.key === 'Escape') { setTyped(null); setMistake(''); } }} />
      <span className="date-open"><Icon name="calendar" size={16} /><input ref={native} type="date" tabIndex={-1} aria-label={`${label}, in a calendar`} min={first} max={last} value={value} onClick={() => { try { native.current?.showPicker(); } catch { /* This browser opens its calendar by itself. */ } }} onChange={event => { const iso = event.target.value; if (iso && iso >= first && iso <= last) onChange(iso); }} /></span>
      <small id={`${id}-says`} role="status" className="is-error">{mistake}</small>
    </div>
  </div>;
}

/** A choice that belongs to another page: it can be read here, but not changed. */
export function Fixed({ label, children, title }: { label: string; children: ReactNode; title?: string }) {
  return <div className="field is-fixed" title={title}><span>{label}</span><b>{children}</b></div>;
}
