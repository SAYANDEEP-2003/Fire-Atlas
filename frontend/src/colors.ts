/** The colours of the three measures. Checked for colour-blind readers against the panel colour. */
export const SERIES = { harmonized: '#e8692a', modis: '#8f8bff', viirs: '#1fa98f' } as const;
export const INK = { strong: '#f3efe6', normal: '#c2cad4', quiet: '#8c9bab', line: '#223044', panel: '#0f1722', page: '#080d14', chart: '#3d5a73' };

export type RampName = 'ember' | 'viridis' | 'cividis';
export const RAMPS: Record<RampName, { label: string; note: string; stops: string[] }> = {
  ember: { label: 'Ember', note: 'Dark to bright', stops: ['#3a1c1d', '#6b2820', '#a63c1f', '#dc5f24', '#f79a42', '#ffe3a0'] },
  viridis: { label: 'Viridis', note: 'Colour-blind safe', stops: ['#440154', '#414487', '#2a788e', '#22a884', '#7ad151', '#fde725'] },
  cividis: { label: 'Cividis', note: 'Colour-blind safe, also in print', stops: ['#00224e', '#35456c', '#666970', '#948e77', '#c8b866', '#fee838'] },
};
/** Less than usual, about usual, more than usual. */
export const DIVERGING = ['#3f8ddb', '#2f5f91', '#3a3f4b', '#a5491f', '#f07a35'];

const rgb = (hex: string) => [1, 3, 5].map(i => parseInt(hex.slice(i, i + 2), 16));

/** A colour along the ramp for a share between 0 and 1. */
export function rampColor(stops: string[], share: number): string {
  const position = Math.min(1, Math.max(0, share)) * (stops.length - 1);
  const index = Math.min(stops.length - 2, Math.floor(position));
  const [from, to] = [rgb(stops[index]), rgb(stops[index + 1])];
  return `rgb(${from.map((channel, i) => Math.round(channel + (to[i] - channel) * (position - index))).join(',')})`;
}
/** Fire counts are very uneven, so colours follow the square root of the count. */
export const share = (value: number, top: number) => top > 0 ? Math.sqrt(Math.max(0, value) / top) : 0;
export const readable = (stops: string[], part: number) => {
  const [r, g, b] = rampColor(stops, part).match(/\d+/g)!.map(Number);
  return (r * 299 + g * 587 + b * 114) / 1000 > 140 ? '#15110d' : '#f3efe6';
};
