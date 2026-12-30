import { createContext, useContext, useRef, useState, type ReactNode } from 'react';
import { savePicture } from '../picture';

const PATHS: Record<string, string> = {
  overview: 'M4 13h6V4H4zM14 20h6v-9h-6zM4 20h6v-3H4zM14 7h6V4h-6z',
  map: 'M9 4 3 6.500v13.500l6-2.500 6 2.500 6-2.500V4l-6 2.500zM9 4v13.500M15 6.500V20',
  calendar: 'M4 6h16v14H4zM4 10.500h16M8.500 3.500v4M15.500 3.500v4M8 14.500h.01M12 14.500h.01M16 14.500h.01M8 17.500h.01M12 17.500h.01',
  compare: 'M4 19h16M4 15l4.500-5 4 3L20 5M15 5h5v5',
  scale: 'M12 4v16M8 20h8M5 7h14M5 7l-2.500 6a2.800 2.800 0 0 0 5 0zM19 7l-2.500 6a2.800 2.800 0 0 0 5 0z',
  download: 'M12 4v11M7.500 11 12 15.500 16.500 11M4.500 19.500h15',
  data: 'M4.500 6.500c0-1.700 3.400-3 7.500-3s7.500 1.300 7.500 3-3.400 3-7.500 3-7.500-1.300-7.500-3zM4.500 6.500v11c0 1.700 3.400 3 7.500 3s7.500-1.300 7.500-3v-11M4.500 12c0 1.700 3.400 3 7.500 3s7.500-1.300 7.500-3',
  rectangle: 'M4 6h16v12H4z', polygon: 'M12 3.500 20.500 10 17 20H7L3.500 10z',
  target: 'M12 3v4M12 17v4M3 12h4M17 12h4M18 12a6 6 0 1 1-12 0 6 6 0 0 1 12 0z',
  globe: 'M21 12a9 9 0 1 1-18 0 9 9 0 0 1 18 0zM3 12h18M12 3c5 5.500 5 12.500 0 18-5-5.500-5-12.500 0-18z',
  close: 'M6 6l12 12M18 6 6 18', left: 'M14.500 5.500 8 12l6.500 6.500', right: 'M9.500 5.500 16 12l-6.500 6.500',
  info: 'M12 11v5.500M12 7.500v.01M21 12a9 9 0 1 1-18 0 9 9 0 0 1 18 0z',
  play: 'M8 5.500v13l10.500-6.500z', pause: 'M8.500 6v12M15.500 6v12',
  layers: 'M12 4 3.500 8.500 12 13l8.500-4.500zM4 12.800l8 4.200 8-4.200M4 16.800l8 4.200 8-4.200',
  full: 'M4 9V4h5M20 9V4h-5M4 15v5h5M20 15v5h-5', home: 'M4 11.500 12 5l8 6.500M6.500 10v9h11v-9',
  link: 'M10 14a4 4 0 0 0 5.700 0l3-3a4 4 0 0 0-5.700-5.700l-1 1M14 10a4 4 0 0 0-5.700 0l-3 3a4 4 0 0 0 5.700 5.700l1-1',
  shrink: 'M9 4v5H4M15 4v5h5M9 20v-5H4M15 20v-5h5', lines: 'M4 6.500h16M4 12h16M4 17.500h16',
  mic: 'M12 3.500a2.800 2.800 0 0 1 2.800 2.800v5.400a2.800 2.800 0 0 1-5.600 0V6.300A2.800 2.800 0 0 1 12 3.500zM6 11.500a6 6 0 0 0 12 0M12 17.500v3',
  send: 'M4.500 12 20 4.500 15 20l-3.500-6.500zM11.500 13.500 20 4.500',
  tour: 'M6 20V4M6 5h11.500l-2.500 3.700 2.500 3.800H6',
  picture: 'M4 5h16v14H4zM4 16l5-5 4 4 2.500-2.500L20 17M15.500 9h.01',
  table: 'M4 5h16v14H4zM4 10h16M4 14.500h16M10 10v9',
};
export function Icon({ name, size = 18 }: { name: string; size?: number }) {
  return <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.700" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true"><path d={PATHS[name]} /></svg>;
}

export interface TableView { columns: string[]; rows: (string | number)[][] }

/** The chosen place in words, and whether its data is made up. Saved pictures carry both. */
export const Shown = createContext({ place: '', made_up: false });

/** A titled box. With `table`, the reader can switch the chart to its numbers. With `picture`, the chart can be saved as a picture. When it shows another place than the chosen one, `picture` names it. */
export function Panel({ title, note, action, table, picture, children, className = '' }: {
  title: string; note?: ReactNode; action?: ReactNode; table?: TableView; picture?: boolean | string; children: ReactNode; className?: string;
}) {
  const [asTable, setAsTable] = useState(false), [failed, setFailed] = useState(false);
  const box = useRef<HTMLElement>(null), shown = useContext(Shown);
  const save = () => { setFailed(false); savePicture(box.current!, typeof picture === 'string' ? picture : shown.place, shown.made_up).catch(() => setFailed(true)); };
  return <section className={`panel ${className}`} ref={box}>
    <header className="panel-head">
      <div><h2>{title}</h2>{note && <p>{note}</p>}</div>
      <div className="panel-actions">{action}
        {picture !== undefined && picture !== false && !asTable && <button className="icon-button" title="Save as a picture" onClick={save}><Icon name="picture" size={16} /><span className="sr-only">Save as a picture</span></button>}
        {table && table.rows.length > 0 && <button className="icon-button" aria-pressed={asTable} title={asTable ? 'Show the chart' : 'Show the numbers'} onClick={() => setAsTable(!asTable)}><Icon name="table" size={16} /><span className="sr-only">{asTable ? 'Show the chart' : 'Show the numbers'}</span></button>}</div>
    </header>
    {failed && <p className="notice" role="alert">This browser could not make the picture.</p>}
    {asTable && table ? <div className="table-scroll" tabIndex={0}><table><thead><tr>{table.columns.map(name => <th key={name} scope="col">{name}</th>)}</tr></thead>
      <tbody>{table.rows.map((row, i) => <tr key={i}>{row.map((cell, j) => <td key={j}>{cell}</td>)}</tr>)}</tbody></table></div> : children}
  </section>;
}

export function Choice<T extends string>({ label, value, options, onChange }: {
  label: string; value: T; options: { value: T; label: string }[]; onChange: (value: T) => void;
}) {
  return <div className="choice" role="group" aria-label={label}>{options.map(option =>
    <button key={option.value} aria-pressed={value === option.value} onClick={() => onChange(option.value)}>{option.label}</button>)}</div>;
}

export function Stat({ label, value, note, color }: { label: string; value: string; note?: ReactNode; color?: string }) {
  return <div className="stat"><span className="stat-label">{color && <i style={{ background: color }} />}{label}</span><strong>{value}</strong>{note && <small>{note}</small>}</div>;
}

export function Legend({ items }: { items: { color: string; label: string; kind?: 'line' | 'band' | 'dot' }[] }) {
  return <div className="legend">{items.map(item => <span key={item.label}><i className={item.kind ?? 'dot'} style={{ background: item.color }} />{item.label}</span>)}</div>;
}

export function Waiting({ resource, empty = 'Nothing is stored for this selection, so its fire activity is unknown.' }: {
  resource: { error: string | null; loading: boolean }; empty?: string;
}) {
  return <div className={`waiting ${resource.error ? 'is-error' : ''}`} role={resource.error ? 'alert' : 'status'}>{resource.error ?? (resource.loading ? 'Loading…' : empty)}</div>;
}
