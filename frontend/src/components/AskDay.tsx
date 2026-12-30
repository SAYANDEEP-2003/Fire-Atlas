import { useEffect, useRef, useState, type FormEvent } from 'react';
import { link, send, useApi } from '../api';
import { whyNoAnswer, type Turn } from '../chat';
import { Icon, Panel } from './ui';

const FIRST = ['Explain this day in simple words', 'Why did it burn here?', 'Why does VIIRS count more than MODIS?'];

/** Questions about the day on the page. It shows only where the server has an assistant. */
export default function AskDay({ day, name, facts }: { day: string; name: string; facts: () => string }) {
  const ready = useApi<{ ready: boolean }>(link(`/day/${day}/chat`));
  const [turns, setTurns] = useState<Turn[]>([]), [text, setText] = useState(''), [asking, setAsking] = useState<string | null>(null), [problem, setProblem] = useState<string | null>(null);
  const now = useRef(0), end = useRef<HTMLDivElement>(null);
  useEffect(() => () => { now.current++; }, []);
  useEffect(() => { if (asking || turns.length) end.current?.scrollIntoView({ block: 'nearest', behavior: matchMedia('(prefers-reduced-motion: reduce)').matches ? 'auto' : 'smooth' }); }, [asking, turns]);
  if (!ready.data?.ready) return null;
  const ask = async (question: string) => {
    if (asking || question.trim().length < 2) return;
    const mine = ++now.current;
    setAsking(question.trim()); setProblem(null); setText('');
    try {
      const said = await send<{ available: boolean; answer?: string; why?: string }>(`/day/${day}/chat`, { question: question.trim(), facts: facts(), before: turns.slice(-2) });
      if (mine !== now.current) return;
      if (said.available && said.answer) setTurns(list => [...list, { question: question.trim(), answer: said.answer! }]);
      else { setProblem(whyNoAnswer(said.why)); setText(question); }
    } catch (error) { if (mine === now.current) { setProblem(error instanceof TypeError ? whyNoAnswer('down') : (error as Error).message); setText(question); } }
    if (mine === now.current) setAsking(null);
  };
  const submit = (event: FormEvent) => { event.preventDefault(); void ask(text); };
  return <Panel title="Ask about this day" note="An assistant explains what this page shows, in the language you write in.">
    <div className="talk" aria-live="polite">
      {turns.map((turn, i) => <div key={i}><p className="talk-asked"><span className="sr-only">You asked: </span>{turn.question}</p><div className="talk-said">{turn.answer.split('\n').map((line, j) => <p key={j}>{line}</p>)}</div></div>)}
      {asking && <div><p className="talk-asked"><span className="sr-only">You asked: </span>{asking}</p><p className="talk-said is-thinking">Reading the figures of {name}…</p></div>}
      <div ref={end} />
    </div>
    {!turns.length && !asking && <div className="talk-first">{FIRST.map(question => <button key={question} type="button" className="button quiet small" onClick={() => void ask(question)}>{question}</button>)}</div>}
    {problem && <p className="notice" role="alert">{problem}</p>}
    <form className="talk-box" onSubmit={submit}>
      <label className="sr-only" htmlFor="ask-day">Your question about this day</label>
      <input id="ask-day" value={text} onChange={event => setText(event.target.value)} maxLength={400} placeholder="Ask anything about this day" autoComplete="off" enterKeyHint="send" />
      <button className="button" type="submit" disabled={Boolean(asking) || text.trim().length < 2}><span>Ask</span><Icon name="right" size={16} /></button>
    </form>
    <p className="day-note">The answers come from a computer model at Groq and can be wrong, so check them against the page. Your question goes to Groq, so leave out anything personal.</p>
  </Panel>;
}
