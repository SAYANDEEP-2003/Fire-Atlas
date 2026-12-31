/** Speech to text, done by the visitor's own browser. The words land in the question box, and nothing is sent until the visitor presses the button. */
import { useEffect, useRef, useState } from 'react';

interface Heard { 0: { transcript: string } }
export interface Ear {
  lang: string; continuous: boolean; interimResults: boolean; start: () => void; stop: () => void; abort: () => void;
  onstart: (() => void) | null; onaudiostart: (() => void) | null; onspeechstart: (() => void) | null; onnomatch: (() => void) | null;
  onresult: ((event: { results: ArrayLike<Heard> }) => void) | null; onerror: ((event: { error: string }) => void) | null; onend: (() => void) | null;
}
/** Off, on the way to the microphone, or really hearing. */
export type Hearing = 'off' | 'connecting' | 'listening';
type Maker = new () => Ear;
const maker = (): Maker | undefined => { const own = globalThis as unknown as { SpeechRecognition?: Maker; webkitSpeechRecognition?: Maker }; return own.SpeechRecognition ?? own.webkitSpeechRecognition; };

/** Joins what was typed before with what was heard, and never makes it longer than the server takes. */
export function joined(before: string, heard: string, most: number): string {
  const said = heard.replace(/\s+/g, ' ').trim(), typed = before.trimEnd();
  return (typed && said ? `${typed} ${said}` : typed || said).slice(0, most);
}
/** The parts of what was heard as one text. Some phones send each part again with the next words added, and those must not stand there twice. */
export function wordsOf(parts: string[]): string {
  const kept: string[] = [];
  for (const part of parts.map(text => text.replace(/\s+/g, ' ').trim()).filter(Boolean)) {
    if (kept.length && `${part} `.toLowerCase().startsWith(`${kept[kept.length - 1]} `.toLowerCase())) kept.pop();
    kept.push(part);
  }
  return kept.join(' ');
}
/** Why nothing was heard, in words. */
export function whyNotHeard(error: string): string {
  if (error === 'not-allowed' || error === 'service-not-allowed') return 'This browser does not let the page hear you. Allow the microphone beside the address, or type your question.';
  if (error === 'audio-capture') return 'No microphone was found. You can type your question.';
  if (error === 'no-speech' || error === 'no-match') return 'Nothing was heard. Press the microphone and try again, or type.';
  if (error === 'network') return 'Your browser could not turn speech into text just now. You can type your question.';
  if (error === 'slow') return 'The microphone did not connect. Press it again, or type your question.';
  return 'Speech to text did not work just now. You can type your question.';
}

const PERMISSION = 30_000, CONNECT = 8_000, SILENCE = 3_000;      // milliseconds
const AGAIN = new Set(['network', 'no-speech', 'no-match', 'aborted', 'language-not-supported']);

/**
 * One question that is spoken. It says "listening" only when the browser reports that it takes in sound, never when the button is pressed.
 * If the browser ends without a word, it is asked once more, and then the visitor is told.
 */
export function hear({ make, lang, phone, onWords, onHearing, onTrouble }: {
  make: () => Ear; lang: string; phone: boolean; onWords: (words: string) => void; onHearing: (hearing: Hearing) => void; onTrouble: (error: string) => void;
}): { stop: () => void; abort: () => void } {
  let ear: Ear | null = null, over = false, words = '', first = '', wanted = lang, timer: ReturnType<typeof setTimeout> | undefined, asked = false;
  const later = (ms: number, act: () => void) => { clearTimeout(timer); timer = setTimeout(act, ms); };
  const finish = (error = '') => { if (over) return; over = true; clearTimeout(timer); ear = null; onHearing('off'); if (error) onTrouble(error); };
  const giveUp = (error: string) => { const now = ear; finish(error); now?.abort(); };
  /** The browser may still hand over its last words. If it says nothing more, the end comes from here. */
  const stop = () => { asked = true; ear?.stop(); if (ear) later(SILENCE, () => giveUp(words ? '' : 'no-speech')); };
  const open = () => {
    let error = '', hears = false;
    const made = make(), mine = () => !over && ear === made; ear = made;
    const listens = () => { if (!mine() || hears) return; hears = true; clearTimeout(timer); onHearing('listening'); };
    onHearing('connecting');
    made.lang = wanted; made.interimResults = true; made.continuous = !phone;         // a phone ends each sentence by itself
    made.onstart = () => { if (mine() && !hears) later(CONNECT, () => giveUp('slow')); };
    made.onaudiostart = made.onspeechstart = listens;
    made.onresult = event => {
      if (!mine()) return;
      listens(); const now = wordsOf(Array.from(event.results, item => item[0].transcript));
      if (now && now !== words) { words = now; onWords(now); }
      if (words) later(SILENCE, stop);
    };
    made.onnomatch = () => { error ||= 'no-match'; };
    made.onerror = event => { error = event.error || 'other'; };
    made.onend = () => {
      if (!mine()) return;
      if (words) return finish();
      error ||= 'no-speech';
      if (first || asked || !AGAIN.has(error)) return finish(first && error === 'not-allowed' ? first : error);
      first = error; if (error === 'language-not-supported') wanted = 'en-US';
      open();
    };
    later(PERMISSION, () => giveUp('slow'));          // the browser may be asking whether the page may hear
    try { made.start(); } catch { if (mine()) finish(first || 'other'); }
  };
  open();
  return { stop, abort: () => giveUp('') };
}

export function useSpeech({ text, onText, most }: { text: string; onText: (text: string) => void; most: number }) {
  const [hearing, setHearing] = useState<Hearing>('off'), [trouble, setTrouble] = useState(''), ear = useRef<ReturnType<typeof hear> | null>(null), write = useRef(onText); write.current = onText;
  const quiet = () => { const now = ear.current; ear.current = null; now?.abort(); };
  useEffect(() => quiet, []);
  const start = () => {
    const Make = maker(); if (!Make) return;
    const before = text; quiet(); setTrouble('');
    ear.current = hear({ make: () => new Make(), lang: navigator.language || 'en-IN', phone: /Android|iPhone|iPad/i.test(navigator.userAgent), onHearing: setHearing,
      onWords: words => write.current(joined(before, words, most)), onTrouble: error => setTrouble(whyNotHeard(error)) });
  };
  return { able: Boolean(maker()), hearing, trouble, turn: () => hearing === 'off' ? start() : hearing === 'connecting' ? quiet() : ear.current?.stop(), quiet };
}
