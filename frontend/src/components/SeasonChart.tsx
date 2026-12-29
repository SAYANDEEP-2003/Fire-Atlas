import type { Season } from '../api';
import { SHORT_MONTHS, dateIndex, dateName, day, number } from '../format';

/** Every year's season as a bar from start to end, with its peak, over the usual dates. */
export default function SeasonChart({ season }: { season: Season }) {
  // The axis begins a month and a half before the season, so that a season across the new year stays in one piece.
  const begin = (dateIndex(season.first) - 45 + 365) % 365;
  const length = Math.min(365, (dateIndex(season.last) - dateIndex(season.first) + 365) % 365 + 91);
  const place = (date: string) => Math.min(100, Math.max(0, (dateIndex(date) - begin + 365) % 365 / length * 100));
  const months = SHORT_MONTHS.map((name, i) => ({ name, at: (dateIndex(`${String(i + 1).padStart(2, '0')}-01`) - begin + 365) % 365 / length * 100 })).filter(month => month.at < 97);
  return <div className="season-chart">
    <div className="season-axis" aria-hidden="true"><span /><div>{months.map(month => <span key={month.name} style={{ left: `${month.at}%` }}>{month.name}</span>)}</div></div>
    <div className="season-rows">
      <div className="season-usual" aria-hidden="true"><span /><div>
        {months.map(month => <i key={month.name} className="season-line" style={{ left: `${month.at}%` }} />)}
        <i className="season-band" style={{ left: `${place(season.start.usual)}%`, width: `${Math.max(0, place(season.end.usual) - place(season.start.usual))}%` }} />
        <i className="season-peak-line" style={{ left: `${place(season.peak.usual)}%` }} />
      </div></div>
      {[...season.years].reverse().map(row => <div key={row.year} className="season-row" title={`${row.year}: ${day(row.start)} to ${day(row.end)}, busiest around ${day(row.peak)}, ${number(row.total)} detections`}>
        <span>{row.year}</span><div>
          <i className="season-bar" style={{ left: `${place(row.start)}%`, width: `${Math.max(.6, place(row.end) - place(row.start))}%` }} />
          <i className="season-dot" style={{ left: `${place(row.peak)}%` }} />
        </div></div>)}
    </div>
    <div className="legend"><span><i className="line" style={{ background: '#e8692a' }} />Start to end</span><span><i className="season-dot is-key" />Busiest week</span><span><i className="band" style={{ background: '#1f3040' }} />Usual dates</span></div>
  </div>;
}

export const seasonSentence = (season: Season, first: boolean) =>
  `${first ? 'The main fire season' : 'Another season'} usually runs from ${dateName(season.start.usual)} to ${dateName(season.end.usual)} and is busiest around ${dateName(season.peak.usual)}.`;
