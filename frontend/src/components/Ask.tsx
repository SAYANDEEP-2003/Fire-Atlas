import { useState } from 'react';
import { areaQuery, send, type Selection } from '../api';

interface Answer { answer: string | null; source: string }

/** Optional: a language model answers from the summary's sentences and nothing else. */
export default function Ask({ selection, ready }: { selection: Selection; ready: boolean }) {
  const [question, setQuestion] = useState('');
  const [reply, setReply] = useState('');
  const [busy, setBusy] = useState(false);
  if (!ready) return <p className="hint">To ask questions about these figures, put LLM_API_KEY and LLM_MODEL in the .env file, then reload this page.</p>;
  const ask = async () => {
    setBusy(true);
    try {
      const result = await send<Answer>(`/explain?${areaQuery(selection)}`, { question });
      setReply(result.answer ?? 'The language model did not answer. The figures above are not affected.');
    } catch (error) { setReply((error as Error).message); }
    setBusy(false);
  };
  return <form className="ask" onSubmit={event => { event.preventDefault(); void ask(); }}>
    <label htmlFor="question">Ask about these figures</label>
    <div><input id="question" value={question} minLength={3} maxLength={500} required placeholder="Was this a bad year?" onChange={event => setQuestion(event.target.value)} />
      <button className="button small" disabled={busy}>{busy ? 'Asking…' : 'Ask'}</button></div>
    {reply && <p role="status">{reply}</p>}
    <p className="hint">Written by a language model from the sentences above. They are sent to the service you set up. Check anything important.</p>
  </form>;
}
