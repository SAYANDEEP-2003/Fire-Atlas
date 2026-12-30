import type { Status } from '../api';
import { SERIES } from '../colors';
import { day } from '../format';

/** For each satellite: its launch and the first picture of its camera as marks, and its fire record as a bar until today. */
export default function Records({ status, region }: { status: Status; region: string | null }) {
  const from = Date.parse('1999-07-01'), to = Date.parse(status.today);
  const place = (iso: string) => (Date.parse(iso) - from) / (to - from) * 100;
  const stored = status.regions.find(item => item.code === region)?.sensors;
  const years = Array.from({ length: Math.floor((Number(status.today.slice(0, 4)) - 2000) / 5) + 1 }, (_, i) => 2000 + i * 5);
  return <div className="records">
    {status.records.map(record => {
      const color = SERIES[record.sensor === 'MODIS' ? 'modis' : 'viirs'];
      const have = stored?.[record.source];
      const start = have && have.first > record.first ? have.first : record.first;
      return <div className="record" key={record.satellite}>
        <span><b>{record.satellite}</b><small>{record.sensor}</small></span>
        <div className="record-track">
          <i className="record-before" style={{ left: `${place(record.launched)}%`, width: `${place(record.first) - place(record.launched)}%`, borderColor: color }} />
          <u className="record-launch" style={{ left: `${place(record.launched)}%`, borderColor: color }} title={`Launched ${day(record.launched)}`} />
          {record.first_picture && <u className="record-picture" style={{ left: `${place(record.first_picture)}%`, background: color }} title={`First picture ${day(record.first_picture)}`} />}
          <i className="record-all" style={{ left: `${place(record.first)}%`, right: `${100 - place(record.last ?? status.today)}%`, background: color }} />
          {have && have.last > start && <i style={{ left: `${place(start)}%`, width: `${place(have.last) - place(start)}%`, background: color }} title={`Stored: ${day(start)} to ${day(have.last)}`} />}
        </div>
        <span className="record-first"><b>{day(record.first)}</b>{record.last && <small className="is-over">no data after {day(record.last)}</small>}<small>launched {day(record.launched)}</small>{record.first_picture && <small>first picture {day(record.first_picture)}</small>}</span>
      </div>;
    })}
    <div className="record years-row" aria-hidden="true"><span /><div className="record-track">{years.map(year => <em key={year} style={{ left: `${place(`${year}-01-01`)}%` }}>{year}</em>)}</div><span /></div>
  </div>;
}
