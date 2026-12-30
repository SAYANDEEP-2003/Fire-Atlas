import { areaQuery, link, useApi, type Summary } from '../api';
import { Icon, Panel, Waiting } from '../components/ui';
import { day } from '../format';
import { isDrawn } from '../place';
import type { PageProps } from './types';

export default function DownloadsPage({ selection, version, regions }: PageProps) {
  const name = isDrawn(selection) ? 'The drawn area' : selection.state ?? regions.find(region => region.code === selection.region)?.name ?? 'The whole world';
  const query = areaQuery(selection), place = areaQuery(selection, false);
  const summary = useApi<Summary>(link('/summary', query), version);
  const files = [
    { title: 'Months', type: 'CSV', about: 'MODIS, VIIRS and the common scale for every month', to: link('/reports/series.csv', `${query}&period=month`) },
    { title: 'Days', type: 'CSV', about: 'The same for every day', to: link('/reports/series.csv', `${query}&period=day`) },
    { title: 'Usual months', type: 'CSV', about: 'Median, middle half and range of each month across all years', to: link('/reports/climatology.csv', place) },
    { title: 'Hot spots', type: 'CSV', about: 'Every single detection, with what it counts for on the common scale. Can be large', to: link('/reports/hotspots.csv', query) },
    { title: 'Region report', type: 'PDF', about: 'An illustrated report of the chosen place, in plain words: maps, seasons, days, months and all years, with MODIS, VIIRS and one scale side by side. It covers up to twelve months, and takes the last twelve of a longer period', to: link('/reports/summary.pdf', query) },
  ];
  return <div className="pair wide-left">
    <Panel title="Files" note={`${name}, ${day(selection.start)} to ${day(selection.end)}. Choose another region above, and the files and the words follow.`}>
      <ul className="files">{files.map(file => <li key={file.title}><a href={file.to} download><span className="file-type">{file.type}</span><span><b>{file.title}</b><small>{file.about}</small></span><Icon name="download" /></a></li>)}</ul>
      <p className="after-table">Charts can be taken along too. The picture button at the top right of a chart saves it with its title, its place and what the colours mean.</p>
    </Panel>
    <Panel title="In words" note={name}>
      {summary.data ? <><ul className="sentences">{summary.data.lines.map(line => <li key={line}>{line}</li>)}</ul>
        <a className="button quiet" href={summary.data.imagery.browse_url} target="_blank" rel="noreferrer">NASA satellite picture of {day(summary.data.imagery.day)}</a></> : <Waiting resource={summary} />}
    </Panel>
  </div>;
}
