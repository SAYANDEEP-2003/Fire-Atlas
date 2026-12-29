import { useEffect, useState } from 'react';
import type { Region, Selection } from '../api';
import { addDays } from '../format';
import { Icon } from './ui';

export interface Extent { first: string; last: string }
export function dateChoices({ first, last }: Extent) {
  const year = last.slice(0, 4);
  const back = (days: number) => { const day = addDays(last, -days); return day < first ? first : day; };
  return [
    { id: 'year', label: 'Last 12 months', start: back(364), end: last },
    { id: 'this', label: `${year} so far`, start: `${year}-01-01` < first ? first : `${year}-01-01`, end: last },
    { id: 'five', label: 'Last 5 years', start: back(1825), end: last },
    { id: 'all', label: 'Everything stored', start: first, end: last },
  ];
}

export default function Controls({ regions, states = [], everywhere = false, selection, extent, withDates, onChange }: {
  states?: string[]; everywhere?: boolean; regions: Region[]; selection: Selection; extent: Extent; withDates: boolean; onChange: (selection: Selection) => void;
}) {
  const choices = dateChoices(extent);
  const chosen = choices.find(choice => choice.start === selection.start && choice.end === selection.end)?.id ?? 'custom';
  const [custom, setCustom] = useState(chosen === 'custom');
  const [draft, setDraft] = useState({ start: selection.start, end: selection.end });
  useEffect(() => { setDraft({ start: selection.start, end: selection.end }); setCustom(chosen === 'custom'); }, [selection.start, selection.end, chosen]);
  const drawn = Boolean(selection.bbox || selection.polygon);
  const valid = Boolean(draft.start && draft.end && draft.start <= draft.end);
  return <div className="controls">
    <label className="field"><span>Area</span>
      <select value={drawn ? 'drawn' : selection.region ?? 'all'} onChange={event => {
        if (event.target.value !== 'drawn') onChange({ ...selection, bbox: undefined, polygon: undefined, state: undefined, region: event.target.value === 'all' ? null : event.target.value });
      }}>
        {drawn && <option value="drawn">{selection.polygon ? 'Drawn area' : 'Selected rectangle'}</option>}
        {regions.map(region => <option key={region.code} value={region.code}>{region.name}</option>)}
        {regions.length > 1 && <option value="all">{everywhere ? 'The whole world' : 'All imported countries'}</option>}
      </select>
    </label>
    {!drawn && selection.region && states.length > 0 && <label className="field"><span>Region</span>
      <select value={selection.state ?? ''} onChange={event => onChange({ ...selection, state: event.target.value || undefined })}><option value="">All of it</option>{states.map(name => <option key={name}>{name}</option>)}</select></label>}
    {withDates && <label className="field"><span>Period</span>
      <select value={custom ? 'custom' : chosen} onChange={event => {
        const choice = choices.find(item => item.id === event.target.value);
        if (choice) { setCustom(false); onChange({ ...selection, start: choice.start, end: choice.end }); } else setCustom(true);
      }}>
        {choices.map(choice => <option key={choice.id} value={choice.id}>{choice.label}</option>)}
        <option value="custom">Choose dates</option>
      </select>
    </label>}
    {withDates && custom && <form className="dates" onSubmit={event => { event.preventDefault(); if (valid) onChange({ ...selection, ...draft }); }}>
      <input type="date" aria-label="First day" value={draft.start} min={extent.first} max={extent.last} onChange={event => setDraft({ ...draft, start: event.target.value })} />
      <span>to</span>
      <input type="date" aria-label="Last day" value={draft.end} min={extent.first} max={extent.last} onChange={event => setDraft({ ...draft, end: event.target.value })} />
      <button className="button small" disabled={!valid}>Show</button>
    </form>}
    {drawn && <button className="button quiet small" onClick={() => onChange({ ...selection, bbox: undefined, polygon: undefined })}><Icon name="close" size={14} />Clear the drawn area</button>}
  </div>;
}
