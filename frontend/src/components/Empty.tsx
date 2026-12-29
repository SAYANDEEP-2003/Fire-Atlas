import { Panel } from './ui';

const PYTHON = /win/i.test(navigator.userAgent) ? '..\\.venv\\Scripts\\python' : '../.venv/bin/python';
const COMMANDS = [
  [`${PYTHON} -m fireatlas.cli import India`, 'the fire record of a country from NASA. It needs no key.'],
  [`${PYTHON} -m fireatlas.cli demo`, 'made-up data, to look around. Every page says that it is made up.'],
];

/** What a store without any fires shows: a website that has just started, or a new copy on a computer. */
export default function Empty({ isPublic }: { isPublic: boolean }) {
  return <Panel title="There are no fires here yet">
    {isPublic ? <p>The website has just started and is loading NASA’s fire record, the newest years first. <a href="/progress">See how far it is</a>, and come back in a while.</p> : <>
      <p>Open a second terminal in the <code>backend</code> folder and run one of these. Then reload this page.</p>
      <ul className="sentences">{COMMANDS.map(([command, about]) => <li key={command}><code>{command}</code><br />{about}</li>)}</ul></>}
  </Panel>;
}
