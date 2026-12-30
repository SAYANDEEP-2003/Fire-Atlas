import { useEffect, useState } from 'react';
import { areaQuery, link, useApi, type Summary } from '../api';
import { Icon, Panel, Waiting } from '../components/ui';
import { day } from '../format';
import { isDrawn } from '../place';
import { patient } from '../patient';
import type { PageProps } from './types';

interface Ready { url: string; name: string; size: string }
/** The report takes the server a few seconds. So it is prepared while the page is open, and a click only saves it. */
function usePrepared(address: string): Ready | 'going' | null {
  const [state, setState] = useState<Ready | 'going' | null>('going');
  useEffect(() => {
    const stop = new AbortController();
    let url = '';
    setState('going');
    const timer = setTimeout(() => {
      patient(address, stop.signal).then(async response => {
        if (!response.ok) throw new Error();
        const file = await response.blob();
        if (stop.signal.aborted) return;
        url = URL.createObjectURL(file);
        setState({ url, name: /filename="([\w.-]+)"/.exec(response.headers.get('Content-Disposition') ?? '')?.[1] ?? 'fire-atlas-report.pdf', size: `${(file.size / 1e6).toFixed(1)} MB` });
      }).catch(() => { if (!stop.signal.aborted) setState(null); });          // the plain link still works
    }, 700);
    return () => { clearTimeout(timer); stop.abort(); if (url) setTimeout(() => URL.revokeObjectURL(url), 60_000); };
  }, [address]);
  return state;
}

export default function DownloadsPage({ selection, version, regions }: PageProps) {
  const name = isDrawn(selection) ? 'The drawn area' : selection.state ?? regions.find(region => region.code === selection.region)?.name ?? 'The whole world';
  const query = areaQuery(selection), place = areaQuery(selection, false);
  const summary = useApi<Summary>(link('/summary', query), version);
  const report = link('/reports/summary.pdf', query), prepared = usePrepared(report);
  const ready = prepared && prepared !== 'going' ? prepared : null;
  const files: { title: string; type: string; about: string; to: string; name?: string; state?: string }[] = [
    { title: 'Months', type: 'CSV', about: 'MODIS, VIIRS and the common scale for every month', to: link('/reports/series.csv', `${query}&period=month`) },
    { title: 'Days', type: 'CSV', about: 'The same for every day', to: link('/reports/series.csv', `${query}&period=day`) },
    { title: 'Usual months', type: 'CSV', about: 'Median, middle half and range of each month across all years', to: link('/reports/climatology.csv', place) },
    { title: 'Hot spots', type: 'CSV', about: 'Every single detection, with what it counts for on the common scale. Can be large', to: link('/reports/hotspots.csv', query) },
    { title: 'Region report', type: 'PDF', about: 'An illustrated report of the chosen place, in plain words: maps, seasons, days, months and all years, with MODIS, VIIRS and one scale side by side. It covers up to twelve months, and takes the last twelve of a longer period', to: ready?.url ?? report, name: ready?.name,
      state: ready ? `Ready to save, ${ready.size}` : prepared === 'going' ? 'Being prepared for this place and these dates…' : undefined },
  ];
  return <div className="pair wide-left">
    <Panel title="Files" note={`${name}, ${day(selection.start)} to ${day(selection.end)}. Choose another region above, and the files and the words follow.`}>
      <ul className="files">{files.map(file => <li key={file.title}><a href={file.to} download={file.name ?? true}><span className="file-type">{file.type}</span><span><b>{file.title}</b><small>{file.about}</small>{file.state && <small className={file.name ? 'is-ready' : 'is-going'} role="status">{file.state}</small>}</span><Icon name="download" /></a></li>)}</ul>
      <p className="after-table">Charts can be taken along too. The picture button at the top right of a chart saves it with its title, its place and what the colours mean.</p>
    </Panel>
    <Panel title="In words" note={name}>
      {summary.data ? <><ul className="sentences">{summary.data.lines.map(line => <li key={line}>{line}</li>)}</ul>
        <a className="button quiet" href={summary.data.imagery.browse_url} target="_blank" rel="noreferrer">NASA satellite picture of {day(summary.data.imagery.day)}</a></> : <Waiting resource={summary} />}
    </Panel>
  </div>;
}
