import { useEffect, useState } from 'react';
import { areaQuery, link, useApi, type Summary } from '../api';
import { Icon, Panel, Waiting } from '../components/ui';
import { day } from '../format';
import { isDrawn } from '../place';
import { LONGEST, prepareAll, type Made, type Prepared, type Wanted } from '../prepare';
import type { PageProps } from './types';

/** All files of one place and its dates, made while the page is open. They open together, so none is there before the others. */
function usePrepared(wanted: Wanted[], turn: number): Prepared {
  const key = `${turn} ${wanted.map(file => file.to).join(' ')}`, [done, setDone] = useState<{ key: string; files: Made[] | null }>({ key: '', files: null });
  useEffect(() => {
    const stop = new AbortController();
    let made: string[] = [], late = 0;
    const timer = setTimeout(() => {
      late = window.setTimeout(() => { setDone({ key, files: null }); stop.abort(); }, LONGEST);
      prepareAll(wanted, stop.signal, made).then(files => { if (!stop.signal.aborted) setDone({ key, files }); })
        .catch(() => { if (!stop.signal.aborted) setDone({ key, files: null }); stop.abort(); }).finally(() => clearTimeout(late));
    }, 700);
    return () => { clearTimeout(timer); clearTimeout(late); stop.abort(); setTimeout(() => made.forEach(url => URL.revokeObjectURL(url)), 60_000); };
  }, [key]);
  return done.key !== key ? 'going' : done.files ?? 'failed';           // what belongs to another place is never offered
}

export default function DownloadsPage({ selection, version, regions }: PageProps) {
  const name = isDrawn(selection) ? 'The drawn area' : selection.state ?? regions.find(region => region.code === selection.region)?.name ?? 'The whole world';
  const query = areaQuery(selection), place = areaQuery(selection, false);
  const summary = useApi<Summary>(link('/summary', query), version);
  const [turn, setTurn] = useState(0);
  const files: (Wanted & { name: string; title: string; type: string; about: string })[] = [
    { title: 'Months', type: 'CSV', about: 'MODIS, VIIRS and the common scale for every month', to: link('/reports/series.csv', `${query}&period=month`), name: 'fire-atlas-per-month.csv' },
    { title: 'Days', type: 'CSV', about: 'The same for every day', to: link('/reports/series.csv', `${query}&period=day`), name: 'fire-atlas-per-day.csv' },
    { title: 'Usual months', type: 'CSV', about: 'Median, middle half and range of each month across all years', to: link('/reports/climatology.csv', place), name: 'fire-atlas-usual-months.csv' },
    { title: 'Hot spots', type: 'CSV', about: 'Every single detection, with what it counts for on the common scale. Can be large', to: link('/reports/hotspots.csv', query), name: 'fire-atlas-hotspots.csv', long: true },
    { title: 'Region report', type: 'PDF', about: 'An illustrated report of the chosen place, in plain words: maps, seasons, days, months and all years, with MODIS, VIIRS and one scale side by side. It covers up to twelve months, and takes the last twelve of a longer period', to: link('/reports/summary.pdf', query), name: 'fire-atlas-report.pdf' },
  ];
  files.push({ title: 'About these files', type: 'TXT', about: 'What each column means, its unit, how exact it is, and how to name NASA as the source', to: link('/reports/about.txt', query), name: 'fire-atlas-about.txt' });
  const prepared = usePrepared(files, turn), ready = Array.isArray(prepared) ? prepared : null, going = prepared === 'going';
  const state = <p className={`files-state ${ready ? 'is-ready' : 'is-going'}`} role="status">{ready ? <><i aria-hidden="true" />Ready to download</> : going ? 'Preparing the files for download' : <>The files could not be prepared. <button className="link" onClick={() => setTurn(turn + 1)}>Try again</button></>}</p>;
  return <div className="pair wide-left">
    <Panel title="Files" beside={state} note={`${name}, ${day(selection.start)} to ${day(selection.end)}. Choose another region above, and the files and the words follow.`}>
      <ul className="files" aria-busy={going}>{files.map((file, at) => { const made = ready?.[at];
        return <li key={file.title}><a {...(made?.url ? { href: made.url, download: made.name ?? file.name } : { role: 'link', 'aria-disabled': true })}><span className="file-type">{file.type}</span>
          <span><b>{file.title}</b><small>{file.about}</small>{made && <small className={made.url ? 'file-size' : 'file-why'}>{made.size ?? made.why}</small>}</span>
          {going ? <span className="turning" aria-hidden="true" /> : <Icon name="download" />}</a></li>; })}</ul>
      <p className="after-table">Charts can be taken along too. The picture button at the top right of a chart saves it with its title, its place and what the colours mean.</p>
    </Panel>
    <Panel title="In words" note={name}>
      {summary.data ? <><ul className="sentences">{summary.data.lines.map(line => <li key={line}>{line}</li>)}</ul>
        <a className="button quiet" href={summary.data.imagery.browse_url} target="_blank" rel="noreferrer">NASA satellite picture of {day(summary.data.imagery.day)}</a></> : <Waiting resource={summary} />}
    </Panel>
  </div>;
}
