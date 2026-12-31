/** Seconds until the news is asked for again, or 0 when it is time to stop. */
export function askAgain(unfinished: boolean | undefined, asked: number): number {
  return !unfinished || asked >= 24 ? 0 : asked < 3 ? 8 : 25;
}

/** Says plainly why no news is shown. That there is none is only said when the archive has answered. */
export function whyNoNews(why: string | undefined, place: string, date: string, waiting: boolean): string {
  if (waiting) return 'The free news archive has not answered yet. This page asks again by itself, so the news can still appear here.';
  if (why === 'too old') return `No news reported for ${place} on ${date} regarding fires. The free news archive starts in April 2013.`;
  if (why === 'no story' || why === 'not about') return `No news reported for ${place} on ${date} regarding fires.`;
  if (why === 'not in English') return `The free news archive only has fire stories in other languages for ${place} on ${date}, and they could not be translated.`;
  return 'The free news archive did not answer for several minutes, so it is not known whether there is news. Open this day again later.';
}
