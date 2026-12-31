/** Whether the years of a record rise or fall, by two methods that single extreme years hardly move. */
export interface Trend { first: number; last: number; n: number; percent: number | null; p: number }

const middle = (list: number[]) => { const sorted = [...list].sort((a, b) => a - b), half = sorted.length >> 1; return sorted.length % 2 ? sorted[half] : (sorted[half - 1] + sorted[half]) / 2; };
/** The share of a normal distribution beyond z on both sides (Abramowitz and Stegun 7.1.26). */
function beyond(z: number): number {
  const x = Math.abs(z) / Math.SQRT2, t = 1 / (1 + .3275911 * x);
  return Math.min(1, ((((1.061405429 * t - 1.453152027) * t + 1.421413741) * t - .284496736) * t + .254829592) * t * Math.exp(-x * x));
}

/**
 * Theil-Sen: the middle of the slopes between all pairs of years, in percent of a middle year.
 * Mann-Kendall: how often years without any trend would rise or fall as steadily by chance, with the correction for equal values.
 * Fewer than ten years are too few to say.
 */
export function trendOf(rows: { year: number; value: number }[]): Trend | null {
  const n = rows.length;
  if (n < 10) return null;
  const slopes: number[] = [], same = new Map<number, number>();
  let steady = 0;
  for (let i = 0; i < n; i++) {
    same.set(rows[i].value, (same.get(rows[i].value) ?? 0) + 1);
    for (let j = i + 1; j < n; j++) { slopes.push((rows[j].value - rows[i].value) / (rows[j].year - rows[i].year)); steady += Math.sign(rows[j].value - rows[i].value); }
  }
  const ties = [...same.values()].reduce((sum, t) => sum + t * (t - 1) * (2 * t + 5), 0), spread = (n * (n - 1) * (2 * n + 5) - ties) / 18;
  const usual = middle(rows.map(row => row.value));
  return { first: rows[0].year, last: rows[n - 1].year, n, percent: usual > 0 ? middle(slopes) / usual * 100 : null,
    p: spread > 0 ? beyond((steady - Math.sign(steady)) / Math.sqrt(spread)) : 1 };
}

const chance = (p: number) => p < .001 ? 'p < 0.001' : `p = ${p.toFixed(p < .1 ? 3 : 2)}`;
/** The trend in plain words. A change that chance could make as well is not called one. */
export function trendText(trend: Trend): string {
  const { first, last, percent, p } = trend, how = `(Theil-Sen slope and Mann-Kendall test, ${chance(p)})`;
  if (percent == null) return `From ${first} to ${last}, most years had too little fire here to speak of a trend.`;
  const size = Math.abs(percent) < .05 ? null : `about ${Math.abs(percent).toFixed(1)}% ${percent > 0 ? 'more' : 'less'} each year`;
  return p >= .05 ? `No clear trend from ${first} to ${last}. The years go up and down too much, so chance alone could make the slope${size ? ` of ${size}` : ''} ${how}.`
    : size ? `From ${first} to ${last}, one scale shows ${size}. Years without a trend would rarely change this steadily ${how}.` : `No clear trend from ${first} to ${last} ${how}.`;
}
