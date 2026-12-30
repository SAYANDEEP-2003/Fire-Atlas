/** The rules behind the fields in which a reader can either type or choose: what fits the typed letters, and which dates and times are understood. */
import { MONTHS } from './format.ts';

/** `also` holds other words that find the option, such as the number of a month. */
export interface Option { value: string; label: string; also?: string; disabled?: boolean }

const plain = (text: string) => text.normalize('NFD').replace(/\p{M}/gu, '').toLowerCase().trim();
/** The options that fit what was typed. Those that begin with it come first, then those with a word that begins with it, then the rest. */
export function fitting(options: Option[], typed: string): Option[] {
  const wanted = plain(typed);
  if (!wanted) return options;
  const rank = (option: Option) => {
    const label = plain(option.label), also = plain(option.also ?? '');
    if (label === wanted || also.split(' ').includes(wanted)) return 0;
    if (label.startsWith(wanted)) return 1;
    if (label.split(/[^\p{L}\p{N}]+/u).some(word => word.startsWith(wanted))) return 2;
    return label.includes(wanted) ? 3 : 9;
  };
  return options.map(option => ({ option, at: rank(option) })).filter(item => item.at < 9).sort((a, b) => a.at - b.at).map(item => item.option);
}
/** The one option that the typed letters mean, or nothing when several are still possible. */
export function meant(options: Option[], typed: string): Option | null {
  const wanted = plain(typed), open = fitting(options, typed).filter(option => !option.disabled);
  if (!wanted) return null;
  return open.find(option => plain(option.label) === wanted) ?? (open.length === 1 ? open[0] : null);
}

const real = (year: number, month: number, date: number) => {
  const text = `${String(year).padStart(4, '0')}-${String(month).padStart(2, '0')}-${String(date).padStart(2, '0')}`, made = new Date(`${text}T00:00:00Z`);
  return !Number.isNaN(made.getTime()) && made.toISOString().startsWith(text) ? text : null;
};
/** Reads "12 Jun 2026", "June 12, 2026", "12/6/2026" (the day first) and "2026-06-12". */
export function readDate(text: string): string | null {
  const parts = plain(text).split(/[^\p{L}\p{N}]+/u).filter(Boolean).map(part => part.replace(/^(\d{1,2})(st|nd|rd|th)$/, '$1'));
  if (parts.length !== 3) return null;
  const named = parts.findIndex(part => /^\p{L}{3,}$/u.test(part));
  if (named >= 0) {
    const month = MONTHS.findIndex(name => name.toLowerCase().startsWith(parts[named])) + 1, [a, b] = parts.filter((_, i) => i !== named);
    if (!month || !/^\d+$/.test(a + b)) return null;
    return a.length === 4 ? real(Number(a), month, Number(b)) : b.length === 4 ? real(Number(b), month, Number(a)) : null;
  }
  if (!parts.every(part => /^\d+$/.test(part))) return null;
  const [a, b, c] = parts.map(Number);
  return parts[0].length === 4 ? real(a, b, c) : parts[2].length === 4 ? real(c, b, a) : null;
}
/** Reads "14:35", "2:35 pm", "2 pm" and "1435" as "14:35". */
export function readTime(text: string): string | null {
  const found = plain(text).replace(/\./g, ':').replace(/:?\s*(a|p):?m?:?$/, '$1').match(/^(\d{1,2})(?::?(\d{2}))?([ap])?$/);
  if (!found || (!found[2] && !found[3])) return null;
  let hour = Number(found[1]); const minute = Number(found[2] ?? 0);
  if (minute > 59 || (found[3] ? hour < 1 || hour > 12 : hour > 23)) return null;
  if (found[3]) hour = hour % 12 + (found[3] === 'p' ? 12 : 0);
  return `${String(hour).padStart(2, '0')}:${String(minute).padStart(2, '0')}`;
}
