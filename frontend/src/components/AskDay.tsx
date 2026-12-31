import { useCallback, useEffect, useRef, useState, type FormEvent, type KeyboardEvent } from 'react';
import { link, send, useApi } from '../api';
import { greetingAt, idleMood, saidAfter, timeToSay, whyNoAnswer, type Turn } from '../chat';
import { useSpeech } from '../speech';
import Flame, { type Mood } from './Flame';
import { Icon } from './ui';

const FIRST = ['Explain this day in simple words', 'Tell me about it in detail', 'Why did it burn here?', 'Why does VIIRS count more than MODIS?', 'Why did Terra and Suomi NPP stop?', 'What is Fire Atlas?', 'Who are you?'];
const MOST = 400;
const calm = () => window.matchMedia('(prefers-reduced-motion: reduce)').matches;

/** What the box says while a question is spoken. "Listening" comes only when the browser takes in sound. */
const HEARING = { off: '', connecting: 'Connecting… please wait', listening: 'Listening… speak now' };
/** The flame at the bottom right of a day's page. A click opens a small window for questions about the day, about Fire Atlas and about NASA's fire data.
 *  It shows only where the server has an assistant. */
export default function AskDay({ day, name, facts }: { day: string; name: string; facts: () => string }) {
  const ready = useApi<{ ready: boolean }>(link(`/day/${day}/chat`));
  const [open, setOpen] = useState(false), [turns, setTurns] = useState<Turn[]>([]), [text, setText] = useState(''), [asking, setAsking] = useState<string | null>(null), [problem, setProblem] = useState<string | null>(null);
  // It always moves. Only a device that asks every page for less movement gets a still one.
  const [still] = useState(calm), [said, setSaid] = useState<number | null>(null), [idle, setIdle] = useState<Mood>('waving'), [aside, setAside] = useState(false), [greeting, setGreeting] = useState(true), [hello, setHello] = useState(false);
  const now = useRef(0), log = useRef<HTMLDivElement>(null), box = useRef<HTMLElement>(null), input = useRef<HTMLInputElement>(null), flame = useRef<HTMLButtonElement>(null);
  const shown = Boolean(ready.data?.ready), last = turns.at(-1), speech = useSpeech({ text, onText: setText, most: MOST });
  const [hi, setHi] = useState(() => greetingAt(new Date().getHours()));
  useEffect(() => () => { now.current++; }, []);

  // Nobody comes near: it waves, and after a long quiet time it falls asleep. A pointer or the keyboard wakes it.
  useEffect(() => {
    if (!shown || open || still) { setIdle('waving'); return; }
    let quiet = Date.now();
    const wake = () => { quiet = Date.now(); setIdle('waving'); }, button = flame.current;
    const timer = setInterval(() => setIdle(idleMood(Date.now() - quiet)), 1000);
    button?.addEventListener('pointerenter', wake); button?.addEventListener('focus', wake);
    return () => { clearInterval(timer); button?.removeEventListener('pointerenter', wake); button?.removeEventListener('focus', wake); };
  }, [shown, open, still]);
  useEffect(() => { if (!open) { speech.quiet(); return; } setHi(greetingAt(new Date().getHours())); setHello(true); const timer = setTimeout(() => setHello(false), 3600); return () => clearTimeout(timer); }, [open]);
  useEffect(() => { if (!shown) return; const timer = setTimeout(() => { setGreeting(false); if (window.innerWidth <= 820) setAside(true); }, 5000); return () => clearTimeout(timer); }, [shown]);

  // The words of an answer come one after the other, as if the flame says them.
  useEffect(() => {
    if (said == null || !last) return;
    const began = performance.now(), whole = timeToSay(last.answer);
    const timer = setInterval(() => { const gone = performance.now() - began; setSaid(gone >= whole ? null : saidAfter(last.answer, gone)); }, 60);
    return () => clearInterval(timer);
    // It starts once for each answer.
  }, [said == null, last]);
  useEffect(() => { const list = log.current; if (list) list.scrollTop = list.scrollHeight; }, [asking, turns, said, problem, open]);

  // On a phone it leans out of the way while the reader goes down the page.
  useEffect(() => {
    if (!shown || open) { setAside(false); return; }
    let before = window.scrollY;
    const look = () => {
      const here = window.scrollY, end = here + window.innerHeight > document.documentElement.scrollHeight - 80;
      if (Math.abs(here - before) < 12 && !end) return;
      setAside(here > before && !end); before = here;
    };
    window.addEventListener('scroll', look, { passive: true });
    return () => window.removeEventListener('scroll', look);
  }, [shown, open]);
  // The keyboard of a phone lies over the page, so the window moves above it.
  useEffect(() => {
    const seen = window.visualViewport;
    if (!open || !seen) return;
    const lift = () => { box.current?.parentElement?.style.setProperty('--keyboard', `${Math.max(0, Math.round(window.innerHeight - seen.height - seen.offsetTop))}px`); };
    lift(); seen.addEventListener('resize', lift); seen.addEventListener('scroll', lift);
    return () => { seen.removeEventListener('resize', lift); seen.removeEventListener('scroll', lift); };
  }, [open]);
  useEffect(() => { if (open) (window.matchMedia('(pointer: coarse)').matches ? box.current : input.current)?.focus({ preventScroll: true }); }, [open]);
  const close = useCallback(() => { setOpen(false); flame.current?.focus({ preventScroll: true }); }, []);

  if (!shown) return null;
  const ask = async (question: string) => {
    if (asking || question.trim().length < 2) return;
    speech.quiet(); const mine = ++now.current;
    setAsking(question.trim()); setProblem(null); setText(''); setSaid(null);
    try {
      const got = await send<{ available: boolean; answer?: string; why?: string }>(`/day/${day}/chat`, { question: question.trim(), facts: facts(), before: turns.slice(-2) });
      if (mine !== now.current) return;
      if (got.available && got.answer) { setTurns(list => [...list, { question: question.trim(), answer: got.answer! }]); if (!still) setSaid(0); }
      else { setProblem(whyNoAnswer(got.why)); setText(question); }
    } catch (error) { if (mine === now.current) { setProblem(error instanceof TypeError ? whyNoAnswer('down') : (error as Error).message); setText(question); } }
    if (mine === now.current) setAsking(null);
  };
  const submit = (event: FormEvent) => { event.preventDefault(); void ask(text); };
  const keys = (event: KeyboardEvent) => { if (event.key === 'Escape') { event.stopPropagation(); close(); } };
  const mood: Mood = asking ? 'searching' : said != null ? 'speaking' : problem ? 'sorry' : open ? hello ? 'hello' : 'listening' : idle;
  const paragraphs = (answer: string) => answer.split('\n').map((line, i) => <p key={i}>{line}</p>);

  return <div className={`guide${open ? ' is-open' : ''}${aside ? ' is-aside' : ''}`} onKeyDown={keys}>
    <button ref={flame} type="button" className="guide-flame" aria-expanded={open} aria-controls="guide-window" onClick={() => open ? close() : setOpen(true)}>
      <Flame mood={mood} still={still} /><span className="sr-only">{open ? 'Close the questions' : 'Ask the flame about this day or about Fire Atlas'}</span>
    </button>
    {!open && <span className={`guide-hello${greeting ? ' is-new' : ''}`} aria-hidden="true">Hello! 😊 Ask me about this day</span>}
    {open && <section ref={box} id="guide-window" className="guide-window" role="dialog" aria-label="Ask the flame" tabIndex={-1}>
      <header><div><h2>Ask the flame</h2><p>{name}</p></div>
        <button type="button" className="icon-button" title="Close" onClick={close}><Icon name="close" size={16} /><span className="sr-only">Close</span></button></header>
      <div className="talk" ref={log}>
        <div className="talk-said"><p>{hi}! 😊 I am the flame of Fire Atlas, and I am glad you are here.</p><p>Ask me about this day, about Fire Atlas, or about NASA’s fire data, MODIS and VIIRS, in your own language.{speech.able && ' You can type or speak.'}</p></div>
        {!turns.length && !asking && <div className="talk-first">{FIRST.map(question => <button key={question} type="button" className="button quiet small" onClick={() => void ask(question)}>{question}</button>)}</div>}
        {turns.map((turn, i) => { const speaks = said != null && turn === last; return <div key={i}><p className="talk-asked"><span className="sr-only">You asked: </span>{turn.question}</p>
          <div className={`talk-said${speaks ? ' is-speaking' : ''}`} aria-hidden={speaks || undefined} onClick={speaks ? () => setSaid(null) : undefined}>{paragraphs(speaks ? turn.answer.slice(0, said) : turn.answer)}</div></div>; })}
        {asking && <div><p className="talk-asked"><span className="sr-only">You asked: </span>{asking}</p><p className="talk-said is-thinking">Looking it up…</p></div>}
        {problem && <p className="notice" role="alert">{problem}</p>}
      </div>
      <p className="sr-only" aria-live="polite">{asking ? 'Looking it up' : last?.answer}</p>
      <form className="talk-box" onSubmit={submit}>
        <label className="sr-only" htmlFor="ask-day">Your question about this day or about Fire Atlas</label>
        <input ref={input} id="ask-day" value={text} onChange={event => { speech.quiet(); setText(event.target.value); }} maxLength={MOST} placeholder={HEARING[speech.hearing] || 'Ask about this day or Fire Atlas'} autoComplete="off" enterKeyHint="send" />
        {speech.able && <button type="button" className={`button quiet talk-mic ${{ off: '', connecting: 'is-connecting', listening: 'is-on' }[speech.hearing]}`} aria-pressed={speech.hearing !== 'off'} disabled={Boolean(asking)} title={{ off: 'Speak your question', connecting: 'Cancel', listening: 'Stop listening' }[speech.hearing]} onClick={speech.turn}><Icon name="mic" size={18} /><span className="sr-only">{{ off: 'Speak your question. Your words appear in the box, and you send them yourself.', connecting: 'Cancel', listening: 'Stop listening' }[speech.hearing]}</span></button>}
        <button className="button" type="submit" disabled={Boolean(asking) || text.trim().length < 2}><span className="sr-only">Ask</span><Icon name="send" size={18} /></button>
      </form>
      <p className={speech.hearing !== 'off' && text ? 'talk-note is-hearing' : 'sr-only'} role="status">{HEARING[speech.hearing]}</p>
      {speech.trouble && <p className="talk-note" role="alert">{speech.trouble}</p>}
      <small>The flame is a chatbot and can make mistakes, so please check its answers.</small>
    </section>}
  </div>;
}
