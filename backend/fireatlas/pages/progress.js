const NAMES = { MODIS: 'MODIS on Terra and Aqua', SNPP: 'VIIRS on Suomi NPP', NOAA20: 'VIIRS on NOAA-20' };
const DOING = { loading: 'Reading new days from NASA', merging: 'Putting both sensors on one scale', waiting: 'Waiting for NASA\u2019s next data' };
const show = (id, text) => { document.getElementById(id).textContent = text; };
const day = (text) => new Date(`${text}T00:00:00Z`).toLocaleDateString(undefined, { day: 'numeric', month: 'long', year: 'numeric', timeZone: 'UTC' });

async function look() {
  try {
    const answer = await fetch('/api/v1/progress');
    if (!answer.ok) throw new Error();
    const { progress } = await answer.json();
    if (!progress) {
      show('title', 'The record is not loading yet');
      show('lead', 'It starts as soon as the server has NASA\u2019s key.');
      return;
    }
    const whole = Math.floor(progress.percent * 10) / 10;
    show('title', whole >= 100 ? 'The whole record is here' : `${whole}% of the record is here`);
    show('lead', `${DOING[progress.doing] || ''}${progress.at && progress.doing === 'loading' ? `, now at ${day(progress.at)}` : ''}. The newest years come first.`);
    document.getElementById('whole').style.width = `${whole}%`;
    document.querySelector('.bar').setAttribute('aria-valuenow', whole);
    document.getElementById('sources').replaceChildren(...Object.entries(progress.sources).map(([name, source]) => {
      const row = document.createElement('div');
      row.className = 'source';
      const cells = [['b', NAMES[name] || name], ['span', `${source.days.toLocaleString()} of ${source.of.toLocaleString()} days`, 'count'],
        ['span', source.oldest ? `${day(source.oldest)} to ${day(source.newest)}` : 'Not begun yet']];
      row.append(...cells.map(([tag, text, kind]) => Object.assign(document.createElement(tag), { textContent: text, className: kind || '' })));
      return row;
    }));
    show('updated', `Last change: ${new Date(progress.updated).toLocaleString()}`);
  } catch {
    show('lead', 'The server does not answer right now. This page tries again by itself.');
  }
}
look();
setInterval(look, 30000);
