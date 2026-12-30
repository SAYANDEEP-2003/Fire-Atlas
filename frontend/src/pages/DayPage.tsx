import { useEffect, useMemo, useState } from 'react';
import { areaQuery, askAhead, link, useApi, type DayDetail, type DayRecord, type Model, type News, type Seasons, type Weather } from '../api';
import { INK, RAMPS, SERIES, rampColor } from '../colors';
import { factsOf } from '../chat';
import AskDay from '../components/AskDay';
import Chart, { axis, tip, tipHead, tooltip } from '../components/Chart';
import PlaceMap from '../map/PlaceMap';
import { Icon, Panel, Waiting } from '../components/ui';
import { MONTHS, addDays, compact, dateName, day as dayName, daysBetween, number, rankName } from '../format';
import { countryMap, type CountryMap } from '../loading';
import { holds, middleOf, newsSearch } from '../middle';
import { askAgain, whyNoNews } from '../news';
import { reasonsOf } from '../reasons';
import { dayNeeds } from '../needs';
import { ahead, clockName, minutesOf, utcHour, zoneName } from '../zone';
import type { PageProps } from './types';

/** The rating says where a day stands among all days of the record, on one scale: the share of days that had less fire. */
const RATINGS = [{ upTo: 20, name: 'Very low' }, { upTo: 50, name: 'Low' }, { upTo: 80, name: 'Medium' }, { upTo: 95, name: 'High' }, { upTo: 100, name: 'Very high' }];
const colorOf = (step: number) => rampColor(RAMPS.ember.stops, [.12, .32, .52, .74, 1][step]);
const amount = (value: number) => number(value, value < 10 ? 1 : 0);

export default function DayPage({ selection, version, regions, status, outline, frame, day, onDay, open, clock }: PageProps & { day: string; onDay: (iso: string) => void }) {
  const place = areaQuery(selection, false);
  const needs = dayNeeds(selection, day);
  const one = useApi<DayRecord>(needs.one, version);
  const modis = useApi<DayRecord>(needs.modis, version);
  const viirs = useApi<DayRecord>(needs.viirs, version);
  const seasons = useApi<Seasons>(needs.seasons, version);
  const model = useApi<{ model: Model | null }>(needs.model, version);
  const detail = useApi<DayDetail>(needs.detail, version);
  const mine = detail.data?.available && detail.data.day === day ? detail.data : null, country = regions.find(item => item.code === selection.region)?.name, first = mine?.places[0]?.name;
  // The weather belongs to the chosen place. Inside it, it is taken where most of the fire was, and near the middle on a day without fire.
  const hottest = useMemo(() => mine?.cells.reduce<DayDetail['cells'][number] | null>((most, cell) => cell.place === 0 && cell.amount > (most?.amount ?? 0) ? cell : most, null) ?? null, [mine]);
  const [land, setLand] = useState<CountryMap | null>(null);
  useEffect(() => { void countryMap().then(setLand).catch(() => undefined); }, []);
  const drawn = selection.polygon ?? (selection.bbox ? ([[0, 1], [2, 1], [2, 3], [0, 3]] as const).map(([x, y]) => [selection.bbox![x], selection.bbox![y]] as [number, number]) : null);
  const spot = useMemo<[number, number] | null>(() => hottest ? [hottest.west + .125, hottest.south + .125]
    : middleOf(drawn ? [drawn] : outline ?? land?.features.find(item => item.properties.code === selection.region)?.geometry.coordinates.map(part => part[0]) ?? []), [hottest, land, outline, selection]);
  const told = Boolean(detail.error || (detail.data && (!detail.data.available || detail.data.day === day)));        // before that, where it burned is not known
  const weather = useApi<Weather>(status.synthetic || !told || !spot ? null : link(`/day/${day}/weather`, `latitude=${spot[1].toFixed(3)}&longitude=${spot[0].toFixed(3)}${clock.time ? `&at=${utcHour(day, clock.time, clock.zone)}` : ''}`), version);
  // The news is about the place that the reader chose. A drawn area and the whole world have no name in the papers, so there it is the place with the most fire.
  const burned = first && first !== 'Elsewhere' ? first : null, under = useMemo(() => drawn && spot ? land?.features.find(item => holds(item.geometry.coordinates.map(part => part[0]), spot))?.properties.name : null, [land, spot]);
  const about = !told ? null : drawn ? burned ?? under ?? null : selection.state ?? country ?? burned;
  const [asked, setAsked] = useState(0);
  const news = useApi<News>(status.synthetic || !about ? null : link(`/day/${day}/news`, new URLSearchParams({ place: about, ...(selection.state && !drawn && country ? { within: country } : {}) }).toString()), version + asked);
  // While a news source has not answered yet, the question goes on by itself, so the reader need not open the day again.
  useEffect(() => { setAsked(0); }, [about, day]);
  useEffect(() => {
    const seconds = askAgain(news.data?.unfinished, asked);
    if (!seconds || news.loading) return;
    const next = setTimeout(() => setAsked(asked + 1), seconds * 1000);
    return () => clearTimeout(next);
  }, [news.data, news.loading, asked]);
  // The days beside this one are asked for once this one is here, so the arrows turn at once.
  useEffect(() => { if (mine && one.data?.available) askAhead([addDays(day, -1), addDays(day, 1)].filter(iso => iso >= one.data!.first && iso <= one.data!.last).map(iso => dayNeeds(selection, iso).detail), version); }, [mine, one.data, day, version]);
  const at = (record: DayRecord | null, iso: string) => !record?.available || iso < record.first || iso > record.last ? null : record.values[daysBetween(record.first, iso) - 1] ?? null;
  const value = at(one.data, day), seen = { modis: at(modis.data, day), viirs: at(viirs.data, day) };
  const rating = useMemo(() => {
    if (value == null) return null;
    let less = 0, equal = 0, all = 0;
    for (const item of one.data!.values) if (item != null) { all++; if (item < value) less++; else if (item === value) equal++; }
    const share = all > 1 ? (less + (equal - 1) / 2) / (all - 1) * 100 : 0;
    return { share, all, step: RATINGS.findIndex(item => share <= item.upTo) };
  }, [one.data, value]);
  const around = useMemo(() => Array.from({ length: 15 }, (_, i) => { const iso = addDays(day, i - 7); return { iso, value: at(one.data, iso) }; }), [one.data, day]);
  const years = useMemo(() => {
    if (!one.data?.available) return [];
    const [first, last] = [Number(one.data.first.slice(0, 4)), Number(one.data.last.slice(0, 4))];
    return Array.from({ length: last - first + 1 }, (_, i) => `${first + i}${day.slice(4)}`).filter(iso => !Number.isNaN(Date.parse(iso)) && new Date(iso).toISOString().startsWith(iso)).map(iso => ({ iso, value: at(one.data, iso) }));
  }, [one.data, day]);
  /** Where the day stands among the days whose date begins with some text: its place, their number and their sum. */
  const among = (list: (number | null)[]) => { const known = list.filter((item): item is number => item != null); return { place: known.filter(item => item > value!).length + 1, of: known.length, sum: known.reduce((a, b) => a + b, 0) }; };
  const stretch = (first: string, last: string) => { const list: (number | null)[] = []; for (let iso = first; iso <= last; iso = addDays(iso, 1)) list.push(at(one.data, iso)); return list; };
  const bars = (items: { iso: string; value: number | null }[], text: (iso: string) => string) => ({
    animation: false, grid: { left: 8, right: 14, top: 26, bottom: 4, containLabel: true },
    tooltip: { ...tooltip, formatter: (list: { dataIndex: number }[]) => { const item = items[list[0].dataIndex]; return tipHead(dayName(item.iso)) + tip(SERIES.harmonized, 'On one scale', item.value == null ? 'not known' : amount(item.value)); } },
    xAxis: { type: 'category', data: items.map(item => text(item.iso)), ...axis, splitLine: { show: false }, axisLabel: { ...axis.axisLabel, hideOverlap: true } },
    yAxis: { type: 'value', ...axis, axisLine: { show: false }, axisLabel: { ...axis.axisLabel, formatter: (v: number) => compact(v) } },
    series: [{ type: 'bar', barMaxWidth: 30, itemStyle: { borderRadius: [3, 3, 0, 0] }, data: items.map(item => ({ value: item.value, itemStyle: { color: item.iso === day ? SERIES.harmonized : INK.chart } })),
      label: { show: true, position: 'top', color: INK.strong, fontSize: 11, formatter: (item: { dataIndex: number; value: number }) => items[item.dataIndex].iso === day ? amount(item.value) : '' } }],
  });
  const aroundOption = useMemo(() => bars(around, iso => String(Number(iso.slice(8)))), [around]);
  // The hours come in UTC. They are moved to the chosen time zone and start at midnight there.
  const looks = useMemo(() => { const list = detail.data?.available && detail.data.day === day ? detail.data.hours : [], shift = ahead(clock.zone, day), made: { start: number; count: number }[] = []; if (!list.length) return made;
    for (let hour = 0; hour < 24; hour++) { const count = list[hour] ?? 0; made.push({ start: ((hour * 60 + shift) % 1440 + 1440) % 1440, count }); } return made.sort((a, b) => a.start - b.start); }, [detail.data, day, clock.zone]);
  const near = useMemo(() => { if (!clock.time || !looks.length) return null; const asked = minutesOf(clock.time), found = looks.filter(look => look.count).map(look => { const inside = ((asked - look.start) % 1440 + 1440) % 1440; return { ...look, far: inside < 60 ? 0 : Math.min(inside - 60, 1440 - inside) }; }); return found.sort((a, b) => a.far - b.far)[0] ?? null; }, [looks, clock.time]);
  const hoursOption = useMemo(() => ({ animation: false, grid: { left: 8, right: 14, top: 18, bottom: 4, containLabel: true },
    tooltip: { ...tooltip, formatter: (list: { dataIndex: number }[]) => { const look = looks[list[0].dataIndex]; return tipHead(`${clockName(look.start)} to ${clockName(look.start + 60)}`) + tip(SERIES.harmonized, 'Hot spots', number(look.count)); } },
    xAxis: { type: 'category', data: looks.map(look => clockName(look.start)), ...axis, splitLine: { show: false }, axisLabel: { ...axis.axisLabel, hideOverlap: true } }, yAxis: { type: 'value', ...axis, axisLine: { show: false } },
    series: [{ type: 'bar', barMaxWidth: 26, data: looks.map(look => ({ value: look.count, itemStyle: { color: near && look.start === near.start ? SERIES.harmonized : INK.chart, borderRadius: [3, 3, 0, 0] } })) }] }), [looks, near]);
  const yearsOption = useMemo(() => bars(years, iso => iso.slice(0, 4)), [years]);

  if (!one.data?.available || !modis.data || !viirs.data) return <Panel title="This day"><Waiting resource={one.data?.available ? (modis.error ? modis : viirs) : one} /></Panel>;
  const rank = value == null ? null : one.data.usual[daysBetween(one.data.first, day) - 1];
  const where = selection.bbox || selection.polygon ? 'the chosen area' : selection.state ?? regions.find(item => item.code === selection.region)?.name ?? 'the world';
  const most = Math.max(1, seen.modis ?? 0, seen.viirs ?? 0, value ?? 0);
  const raised = Boolean(model.data?.model?.terra_only_scaled && day <= model.data.model.terra_only_until);
  const rows = [
    { key: 'modis', name: 'MODIS', says: raised ? 'hot spots seen from Terra, before Aqua flew' : 'hot spots seen from Terra and Aqua', value: seen.modis, color: SERIES.modis, none: 'No MODIS data is known for this day' },
    { key: 'viirs', name: 'VIIRS', says: 'hot spots seen with the sharper camera', value: seen.viirs, color: SERIES.viirs, none: viirs.data.available && day < firstKnown(viirs.data) ? 'VIIRS was not flying yet' : 'No VIIRS data is known for this day' },
    { key: 'one', name: 'One scale', says: raised ? 'raised to match later years, because only one MODIS satellite was flying' : 'every camera counted as MODIS would count', value, color: SERIES.harmonized, none: 'Not known' },
  ];
  const turn = <div className="day-turn">
    <button className="button quiet small" onClick={() => open('calendar')}><Icon name="calendar" size={15} />Back to the calendar</button>
    <button className="icon-button" disabled={day <= one.data.first} onClick={() => onDay(addDays(day, -1))}><Icon name="left" size={18} /><span className="sr-only">The day before</span></button>
    <button className="icon-button" disabled={day >= one.data.last} onClick={() => onDay(addDays(day, 1))}><Icon name="right" size={18} /><span className="sr-only">The day after</span></button>
  </div>;

  const year = Number(day.slice(0, 4)), month = Number(day.slice(5, 7)) - 1;
  const facts: [string, string][] = [];
  if (value) {
    const inMonth = among(stretch(`${day.slice(0, 7)}-01`, new Date(Date.UTC(year, month + 1, 0)).toISOString().slice(0, 10)));
    const inYear = among(stretch(`${year}-01-01`, `${year}-12-31`)), sameDate = among(years.map(item => item.value));
    const part = (sum: number) => value / sum * 100 < 1 ? 'under 1%' : `${number(value / sum * 100)}%`;
    facts.push([`In ${MONTHS[month]} ${year}`, `Number ${inMonth.place} of ${inMonth.of} days, with ${part(inMonth.sum)} of the month’s fire`],
      [`In ${year}`, `Number ${inYear.place} of ${inYear.of} known days, with ${part(inYear.sum)} of the year’s fire`],
      [`Every ${dateName(day.slice(5))}`, `Number ${sameDate.place} of ${sameDate.of} years`]);
  }
  if (value != null && seasons.data?.seasons.length) {
    const found = seasons.data.seasons.map((season, i) => ({ i, row: season.years.find(item => item.start <= day && day <= item.end) })).find(item => item.row);
    const told = seasons.data.seasons.some(season => season.years.some(item => item.year === year));
    if (found || told) facts.push(['Fire season', found ? `Inside the ${found.i ? 'second' : 'main'} season, which ran from ${dayName(found.row!.start)} to ${dayName(found.row!.end)}` : 'Outside the fire season']);
  }
  const before = at(one.data, addDays(day, -1));
  if (value && before) facts.push(['Against the day before', Math.abs(value / before - 1) < .05 ? 'About the same' : `${value > before ? 'Up' : 'Down'} from ${amount(before)} to ${amount(value)}`]);

  // What makes the day stand out, in sentences. A day that does not stand out is called ordinary.
  const record = one.data, stands: string[] = [];
  if (value) {
    const same = years.filter(item => item.iso !== day && item.value != null).map(item => item.value!).sort((a, b) => a - b), usual = same.length >= 5 ? same[same.length >> 1] : null;
    if (rating!.step === 4) {
      let last = daysBetween(record.first, day) - 2;
      while (last >= 0 && (record.values[last] ?? 0) < value) last--;
      const gap = last < 0 ? null : daysBetween(addDays(record.first, last), day) - 1;
      if (gap === null) stands.push(`No earlier day since ${dayName(record.first)} had this much fire.`);
      else if (gap > 30) stands.push(`It had the most fire since ${dayName(addDays(record.first, last))}.`);
    }
    if (usual && value / usual >= 1.4) stands.push(`It had ${number(value / usual, 1)} times as much fire as a usual ${dateName(day.slice(5))}.`);
    else if (usual && value / usual <= .6) stands.push(`It had only ${number(value / usual * 100)}% of the fire of a usual ${dateName(day.slice(5))}.`);
  }
  const reasons = mine ? reasonsOf(mine, selection.region, new Map(land?.features.map(item => [item.properties.name, item.properties.code]))) : [], air = weather.data?.available ? weather.data : null, hour = clock.time && weather.data?.hour?.available ? weather.data.hour : null;
  const whereName = drawn ? 'the chosen area' : selection.state ?? country ?? 'the world', moment = clock.time ? `${clockName(minutesOf(clock.time))}, ${zoneName(clock.zone)} time` : '';
  const measured = spot && `${number(Math.abs(spot[1]), 1)}° ${spot[1] < 0 ? 'S' : 'N'}, ${number(Math.abs(spot[0]), 1)}° ${spot[0] < 0 ? 'W' : 'E'}`;
  const pairs = (list: [string, number | null | undefined, number, string][]) => <dl className="day-pairs">{list.filter(item => item[1] != null).map(([name, value, digits, unit]) => <div key={name}><dt>{name}</dt><dd>{number(value!, digits)} {unit}</dd></div>)}</dl>;
  const usualWarmth = air?.usual_warmest_c, rain = air?.rain_week_mm;
  const sky = air && usualWarmth != null && rain != null ? `${air.warmest_c >= usualWarmth + 2 ? 'It was hotter than usual' : air.warmest_c <= usualWarmth - 2 ? 'It was cooler than usual' : 'It was about as warm as usual'}${rain < 2 ? ', and nearly no rain fell in the week before. Dry plants burn easily.' : rain > 25 ? ', and much rain fell in the week before. Wet plants burn poorly.' : ', with a little rain in the week before.'}` : null;
  const invented = 'The fires on this page are made up, so there is no real weather or news to show for them.';

  const twoWeeks = rank == null ? 'The two weeks around it cannot be compared with other years yet.' : `The two weeks around it had ${rankName(rank) === 'about usual' ? 'about as much fire as usual' : rankName(rank).replace(/^more/, 'more fire').replace(/^less/, 'less fire')}.`;
  const amounts = (items: { iso: string; value: number | null }[], text: (iso: string) => string) => items.map(item => [text(item.iso), item.value == null ? 'not known' : amount(item.value)] as [string, string]);
  const tellAll = () => factsOf({ where: whereName, within: selection.state && !drawn ? country : null, since: record.first.slice(0, 4), made_up: status.synthetic, rating: value && rating ? { name: RATINGS[rating.step].name, share: rating.share } : null, twoWeeks, counts: rows,
    detail: mine, stands, facts, hours: looks.filter(look => look.count).map(look => `${clockName(look.start)} ${number(look.count)}`), zone: zoneName(clock.zone), weather: weather.data, sky, reasons, news: news.data?.available ? news.data : null,
    around: amounts(around, iso => dateName(iso.slice(5))), years: amounts(years, iso => iso.slice(0, 4)) });

  return <>
    {turn}
    {detail.error && <div className="notice is-error" role="alert">The map and the reasons of this day are missing. {detail.error}</div>}
    <section className="day-rating" aria-label="Fire rating of the day">
      <div className="day-rating-words">
        <span>Fire rating in {where}</span>
        <strong>{value == null ? 'Not known' : value === 0 ? 'No fire seen' : RATINGS[rating!.step].name}</strong>
        <p>{value == null ? 'No satellite data is known for this day, so it has no rating.'
          : <>{value > 0 && <>More fire than on <b>{Math.min(99, Math.floor(rating!.share))} of every 100 days</b> since {one.data.first.slice(0, 4)}. </>}{twoWeeks}</>}</p>
      </div>
      {rating && value! > 0 && <div><div className="day-scale" role="img" aria-label={`${RATINGS[rating.step].name}, on a scale from very low to very high`}>
        {RATINGS.map((item, i) => <div key={item.name} className={i === rating.step ? 'is-here' : ''}><i style={{ background: colorOf(i) }} /><b>{item.name}</b><small>{i ? `${RATINGS[i - 1].upTo} to ${item.upTo}` : `0 to ${item.upTo}`}</small></div>)}
      </div><p className="day-scale-note">The numbers say how many of every 100 days had less fire, counted on one scale.</p></div>}
    </section>
    {mine && mine.places.length > 0 && <Panel title="Where it burned" note="The brighter a cell, the more fire. Zoom in for rivers, towns, streets and buildings.">
      <div className="day-where">
        <PlaceMap key={selection.state ?? ''} query={`${place}&start=${day}&end=${day}`} frame={frame} outline={outline} country={selection.region} skyKey={status.maptiler_key} tall={500} label={`Map of the fire on ${dayName(day)}`} />
        <div><p className="day-lead">{selection.state ? <>All of this fire was in <b>{selection.state}</b></> : <>{mine.places[0].share >= 50 ? 'Most of it was in' : 'The most was in'} <b>{mine.places[0].name}</b>, with {number(mine.places[0].share)}% of the fire{mine.places[1] && <>, and then in <b>{mine.places[1].name}</b> with {mine.places[1].share < 1 ? 'under 1' : number(mine.places[1].share)}%</>}</>}.</p>
          <div className="day-states">{mine.places.slice(0, 6).map(state => <div key={state.name}><b>{state.name}</b><em><i style={{ width: `${Math.max(1, state.share / mine.places[0].share * 100)}%` }} /></em><span>{state.share < 1 ? 'under 1%' : `${number(state.share)}%`}</span></div>)}</div>
          {mine.strongest && <p>The strongest hot spot was in {mine.strongest.place}, at {number(Math.abs(mine.strongest.latitude), 2)}° {mine.strongest.latitude < 0 ? 'S' : 'N'}, {number(Math.abs(mine.strongest.longitude), 2)}° {mine.strongest.longitude < 0 ? 'W' : 'E'}. {mine.strongest.satellite} saw it {mine.strongest.daynight === 'N' ? 'at night' : 'by day'}, giving off {number(mine.strongest.frp_mw)} megawatts of heat.</p>}
          {mine.night_percent != null && <p>{mine.night_percent === 0 ? 'All hot spots were seen by day.' : `${mine.night_percent}% of the hot spots were seen at night.`}</p>}</div>
      </div></Panel>}
    <Panel title="What each satellite camera saw" note="The same day, counted three ways">
      <div className="day-seen">{rows.map(row => <div key={row.key}>
        <span><i style={{ background: row.color }} />{row.name}</span><strong>{row.value == null ? '–' : amount(row.value)}</strong>
        <div className="day-seen-bar"><i style={{ width: `${(row.value ?? 0) / most * 100}%`, background: row.color }} /></div><small>{row.value == null ? row.none : row.says}</small></div>)}</div>
      {!!seen.modis && !!seen.viirs && <p className="after-table">On this day VIIRS counted {number(seen.viirs / seen.modis, 1)} hot spots for each one from MODIS. That comes from its sharper camera and does not mean more fire.</p>}
    </Panel>
    {facts.length > 0 && <Panel title="Why this day stands out" note="Counted on one scale. Number 1 is the day with the most fire."><p className="day-lead">{value === 0 ? 'No fire was seen on this day.' : stands.length ? stands.join(' ') : 'It does not stand out. It was an ordinary day for the time of year.'}</p><dl className="day-facts">{facts.map(([name, text]) => <div key={name}><dt>{name}</dt><dd>{text}</dd></div>)}</dl></Panel>}
    {looks.length > 0 && <Panel picture={`${whereName[0].toUpperCase()}${whereName.slice(1)}, ${dayName(day)}`} title="When the satellites saw it" note={`Hot spots by time of day, in ${zoneName(clock.zone)} time`}>
      {near && <p className="day-lead">You asked about <b>{clockName(minutesOf(clock.time))}</b>. {near.far === 0 ? 'Satellites saw fire in that hour' : 'The nearest look that saw fire was'} <b>between {clockName(near.start)} and {clockName(near.start + 60)}</b>, with {number(near.count)} {near.count === 1 ? 'hot spot' : 'hot spots'}.</p>}
      <Chart option={hoursOption} height={200} label="Hot spots by time of day" />
      <p className="after-table">The satellites pass over only a few times a day, so an empty hour does not mean that nothing burned.</p></Panel>}
    <div className="pair">
      <Panel title={`Weather in ${whereName}`} note={`${dayName(day)}${moment ? `, ${moment}` : ''}`}>
        {hour && <><div className="day-weather"><strong>{number(hour.temperature_c!)} °C</strong><span>at {clockName(minutesOf(clock.time))}</span></div>
          {pairs([['Moisture in the air', hour.humidity_percent, 0, '%'], ['Wind', hour.wind_kmh, 0, 'km/h'], ['Rain in that hour', hour.rain_mm, 1, 'mm']])}</>}
        {air && clock.time && <p className="day-note">{hour ? 'The whole day:' : `The weather services have no figures for ${clockName(minutesOf(clock.time))}, so these are for the whole day.`}</p>}
        {air ? <><div className={hour ? 'day-weather is-small' : 'day-weather'}><strong>{number(air.warmest_c)} °C</strong><span>the warmest of the day{air.coolest_c != null && <>, and {number(air.coolest_c)} °C the coolest</>}</span></div>
          {pairs([['Usual warmest', air.usual_warmest_c, 0, '°C'], ['Rain that day', air.rain_mm, 1, 'mm'], ['Rain in the week before', air.rain_week_mm, 1, 'mm'], ['Moisture in the air', air.humidity_percent, 0, '%'], ['Wind', air.wind_kmh, 0, 'km/h']])}
          {sky && <p className="day-why-more">{sky}</p>}</>
          : !hour && <p className="day-note">{status.synthetic ? invented : weather.loading || !told ? 'Asking for the weather of that day…' : spot ? 'The weather services gave no answer for this day.' : 'The whole world has no single weather. Choose a country, a state or an area.'}</p>}
        {(air || hour) && <p className="day-note">For a square of half a degree at {measured}, {hottest ? 'where it burned most that day' : 'near the middle, as no fire was seen that day'}. From {[...new Map([hour, air].filter(item => item?.source).map(item => [item!.source!, item!.source_url!]))].map(([source, address], i) => <span key={source}>{i > 0 && ' and '}<a href={address} target="_blank" rel="noreferrer">{source}</a></span>)}.</p>}
      </Panel>
      <Panel title="Likely reason for the fires" note="A guess from the place and the month. Satellites see heat, not its cause.">
        {reasons.length ? <><ul className="day-reasons">{reasons.slice(0, 3).map(reason => <li key={reason.key}><strong>{reason.share < 1 ? '<1' : number(reason.share)}%</strong><b>{reason.key === 'unknown' ? '' : 'Likely: '}{reason.key === 'unknown' ? reason.name : reason.name[0].toLowerCase() + reason.name.slice(1)}</b><span>{reason.states.slice(0, 4).join(', ')}. {reason.text}</span></li>)}</ul>
          <p className="day-note">The figures say how much of the day’s fire was in places where this is the usual reason in {MONTHS[month]}. Nobody has checked the single fires.{selection.region !== 'IND' && <> Outside India, the reasons follow <a href="https://doi.org/10.5194/essd-9-697-2017" target="_blank" rel="noreferrer">a study of fires all over the world</a>.</>}</p></>
          : <p className="day-note">{detail.error ? 'This part could not load. Open the day again in a moment.' : !told ? 'Looking at where it burned…' : value && mine ? 'No usual reason is known for this place.' : `${value == null ? 'No satellite data is known for this day' : 'No fire was seen'}, so there is nothing to explain.`}</p>}
      </Panel>
    </div>
    {!status.synthetic && about && <Panel title={`News from ${about}`} note={`Stories about fires there, from ${dayName(addDays(day, -1))} to ${dayName(addDays(day, 5))}`}>
      {news.data?.available && news.data.place && news.data.place !== about && <p className="day-lead">No story is about a fire in {about}, so these are about fires elsewhere in <b>{news.data.place}</b>.</p>}
      {news.data?.available ? <><div className="day-news">{news.data.items.map(item => <article key={item.url}><small>{item.outlet}, {dayName(item.day)}</small><h3><a href={item.url} target="_blank" rel="noreferrer">{item.title}</a></h3>{item.summary && <p>{item.summary}</p>}{item.translated_from && <em>Translated from {item.translated_from} by a computer</em>}<a className="day-more" href={item.url} target="_blank" rel="noreferrer" aria-label={`Read the story: ${item.title}`}>Read the story</a></article>)}</div>
        <p className="day-note">Found by <a href={news.data.source_url} target="_blank" rel="noreferrer">{news.data.source}</a>. The words are the papers’ own. Fire Atlas has not checked these stories, and a story may be about another fire than the one on the map.{askAgain(news.data.unfinished, asked) > 0 && ' Still looking for more.'}</p></>
        : <p className="day-note" role="status">{!news.data ? news.error ?? 'Looking for news from those days…' : whyNoNews(news.data.why, about, selection.state && !drawn ? country ?? null : null, askAgain(news.data.unfinished, asked) > 0)}</p>}
      <p className="day-note"><a href={newsSearch(about, addDays(day, -2), addDays(day, 6))} target="_blank" rel="noreferrer">Look for these days in Google News</a></p>
    </Panel>}
    <div className="pair">
      <Panel picture title="The week before and after" note="On one scale. Click a day to open it.">
        <Chart option={aroundOption} height={220} label={`Fire from ${dayName(around[0].iso)} to ${dayName(around[14].iso)}`} count={15} say={i => `${dayName(around[i].iso)}: ${around[i].value == null ? 'not known' : amount(around[i].value!)}`} onPick={i => { if (at(one.data, around[i].iso) != null) onDay(around[i].iso); }} />
      </Panel>
      <Panel picture title={`${dateName(day.slice(5))} in every year`} note="On one scale. Click a year to open the same date.">
        <Chart option={yearsOption} height={220} label={`Fire on ${dateName(day.slice(5))} of every year`} count={years.length} say={i => `${years[i].iso.slice(0, 4)}: ${years[i].value == null ? 'not known' : amount(years[i].value!)}`} onPick={i => { if (years[i].value != null) onDay(years[i].iso); }} />
      </Panel>
    </div>
    <AskDay key={`${place}${day}`} day={day} name={`${whereName[0].toUpperCase()}${whereName.slice(1)}, ${dayName(day)}`} facts={tellAll} />
  </>;
}

/** The first day that holds a number. */
function firstKnown(record: DayRecord): string {
  const index = record.values.findIndex(value => value != null);
  return index < 0 ? record.last : addDays(record.first, index);
}
