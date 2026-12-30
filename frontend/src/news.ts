/** Seconds until the news is asked for again, or 0 when it is time to stop. */
export function askAgain(unfinished: boolean | undefined, asked: number): number {
  return !unfinished || asked >= 16 ? 0 : asked < 3 ? 8 : 25;
}

/** Says plainly why there is no news about the place. */
export function whyNoNews(why: string | undefined, place: string, within: string | null, waiting: boolean): string {
  const where = within && within !== place ? `${place} or anywhere else in ${within}` : place;
  if (waiting) return 'The free news archive is busy. This page asks again by itself, so the news can still appear here.';
  if (why === 'too old') return 'The free news archive starts in April 2013, so it has nothing for this day.';
  if (why === 'no story') return `The free news archive has no story about fires in ${where} on these days.`;
  if (why === 'not about') return `The free news archive has stories from these days that mention fire or the place, but none of them is about a fire in ${where}, so none is shown.`;
  if (why === 'not in English') return `The free news archive only has stories in other languages about fires in ${where} on these days, and they could not be translated.`;
  return 'The free news archive did not answer for several minutes. Open this day again later.';
}
