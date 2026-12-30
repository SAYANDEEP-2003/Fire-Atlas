import { useEffect, useMemo, useState } from 'react';
import type { Region, Selection } from '../api';
import { addDays, day } from '../format';
import type { Option } from '../pick';
import { areaOf, inArea, inDrawing, inRegion, isDrawn, offers, type Place, type Sketch } from '../place';
import Pick, { DateField, Fixed } from './Pick';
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

const WORLD = 'all', ALL = 'all of it', DRAWN = 'the drawn area';
export const areaName = (place: Place, regions: Region[], everywhere: boolean) => { const area = areaOf(place); return area ? regions.find(region => region.code === area)?.name ?? area : everywhere ? 'The whole world' : 'All imported countries'; };

/** The country. With `fixed` it can be read but not changed. */
export function AreaPick<T extends Place>({ place, regions, everywhere, fixed = false, label = 'Area', onChange }: { place: T; regions: Region[]; everywhere: boolean; fixed?: boolean; label?: string; onChange: (place: T) => void }) {
  const options = useMemo<Option[]>(() => [...regions.map(region => ({ value: region.code, label: region.name, also: region.code })), ...(regions.length > 1 ? [{ value: WORLD, label: everywhere ? 'The whole world' : 'All imported countries', also: 'world all' }] : [])], [regions, everywhere]);
  if (fixed) return <Fixed label={label} title="Change the area on Home, Overview or Map">{areaName(place, regions, everywhere)}</Fixed>;
  return <Pick label={label} value={areaOf(place) ?? WORLD} options={options} onChange={next => onChange(inArea(place, next === WORLD ? null : next))} />;
}
/** Where in the country: all of it, one of its regions, or the area that was drawn on the map, if there is one. */
export function RegionPick<T extends Place>({ place, states, sketch, label = 'Region', onChange }: { place: T; states: string[]; sketch: Sketch | null; label?: string; onChange: (place: T) => void }) {
  const drawn = isDrawn(place), offered = offers(place, sketch);
  const options = useMemo<Option[]>(() => [{ value: ALL, label: 'All of it' }, ...(offered || drawn ? [{ value: DRAWN, label: 'Drawn area' }] : []), ...states.map(name => ({ value: name, label: name }))], [states, offered, drawn]);
  if (options.length < 2) return null;
  return <Pick label={label} value={drawn ? DRAWN : place.state ?? ALL} options={options} onChange={next => next === DRAWN ? sketch && onChange(inDrawing(place, sketch, areaOf(place))) : onChange(inRegion(place, next === ALL ? '' : next))} />;
}

/** Place and dates of a page. What is fixed there is shown as words and changed on Home, Overview or Map. */
export default function Controls({ regions, states = [], everywhere = false, selection, extent, sketch, fixedArea = false, fixedDates = false, onChange, onRemove }: {
  states?: string[]; everywhere?: boolean; regions: Region[]; selection: Selection; extent: Extent; sketch: Sketch | null; fixedArea?: boolean; fixedDates?: boolean; onChange: (selection: Selection) => void; onRemove: () => void;
}) {
  const choices = dateChoices(extent);
  const chosen = choices.find(choice => choice.start === selection.start && choice.end === selection.end)?.id ?? 'custom';
  const [custom, setCustom] = useState(chosen === 'custom');
  useEffect(() => { setCustom(chosen === 'custom'); }, [selection.start, selection.end, chosen]);
  const set = (start: string, end: string) => onChange({ ...selection, start, end });
  return <div className="controls">
    <AreaPick place={selection} regions={regions} everywhere={everywhere} fixed={fixedArea} onChange={onChange} />
    <RegionPick place={selection} states={states} sketch={sketch} onChange={onChange} />
    {fixedDates ? <Fixed label="Dates" title="Change the dates on Home, Overview, Map or Calendar">{selection.start === selection.end ? day(selection.start) : `${day(selection.start)} to ${day(selection.end)}`}</Fixed> : <>
      <Pick label="Period" value={custom ? 'custom' : chosen} options={[...choices.map(choice => ({ value: choice.id, label: choice.label })), { value: 'custom', label: 'Choose dates' }]} onChange={next => {
        const choice = choices.find(item => item.id === next);
        if (choice) { setCustom(false); set(choice.start, choice.end); } else setCustom(true);
      }} />
      {custom && <div className="dates">
        <DateField label="From" value={selection.start} first={extent.first} last={extent.last} onChange={iso => set(iso, iso > selection.end ? iso : selection.end)} />
        <DateField label="to" value={selection.end} first={extent.first} last={extent.last} onChange={iso => set(iso < selection.start ? iso : selection.start, iso)} />
      </div>}</>}
    {isDrawn(selection) && !fixedArea && <button className="button quiet small" onClick={onRemove}><Icon name="close" size={14} />Remove the drawn area</button>}
  </div>;
}
