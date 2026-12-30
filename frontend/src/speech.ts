/** Speech to text, done by the visitor's own browser. The words land in the question box, and nothing is sent until the visitor presses the button. */
import { useEffect, useRef, useState } from 'react';

interface Heard { isFinal: boolean; 0: { transcript: string } }
interface Ear {
  lang: string; continuous: boolean; interimResults: boolean; start: () => void; stop: () => void; abort: () => void;
  onresult: ((event: { results: ArrayLike<Heard> }) => void) | null; onerror: ((event: { error: string }) => void) | null; onend: (() => void) | null;
}
type Maker = new () => Ear;
const maker = (): Maker | undefined => { const own = globalThis as unknown as { SpeechRecognition?: Maker; webkitSpeechRecognition?: Maker }; return own.SpeechRecognition ?? own.webkitSpeechRecognition; };

/** Joins what was typed before with what was heard, and never makes it longer than the server takes. */
export function joined(before: string, heard: string, most: number): string {
  const said = heard.replace(/\s+/g, ' ').trim(), typed = before.trimEnd();
  return (typed && said ? `${typed} ${said}` : typed || said).slice(0, most);
}
/** Why nothing was heard, in words. An empty text means that there is nothing to say. */
export function whyNotHeard(error: string): string {
  if (error === 'not-allowed' || error === 'service-not-allowed') return 'This browser does not let the page hear you. Allow the microphone beside the address, or type your question.';
  if (error === 'audio-capture') return 'No microphone was found. You can type your question.';
  if (error === 'no-speech') return 'Nothing was heard. Press the microphone and try again, or type.';
  if (error === 'network') return 'Your browser could not turn speech into text just now. You can type your question.';
  return error === 'aborted' ? '' : 'Speech to text did not work just now. You can type your question.';
}

export function useSpeech({ text, onText, most }: { text: string; onText: (text: string) => void; most: number }) {
  const [listening, setListening] = useState(false), [trouble, setTrouble] = useState(''), ear = useRef<Ear | null>(null), write = useRef(onText); write.current = onText;
  const stop = () => ear.current?.stop();
  useEffect(() => () => { const now = ear.current; ear.current = null; now?.abort(); }, []);
  const start = () => {
    const Make = maker(); if (!Make || ear.current) return;
    const made = new Make(), before = text; ear.current = made;
    made.lang = navigator.language || 'en-IN'; made.interimResults = true; made.continuous = false;
    made.onresult = event => { if (ear.current === made) write.current(joined(before, Array.from(event.results, item => item[0].transcript).join(' '), most)); };
    made.onerror = event => { if (ear.current === made) setTrouble(whyNotHeard(event.error)); };
    made.onend = () => { if (ear.current === made) { ear.current = null; setListening(false); } };
    setTrouble('');
    try { made.start(); setListening(true); } catch { ear.current = null; setTrouble(whyNotHeard('other')); }
  };
  return { able: Boolean(maker()), listening, trouble, turn: () => listening ? stop() : start(), quiet: () => { const now = ear.current; ear.current = null; setListening(false); now?.abort(); } };
}
