type Ring = [number, number][];
const sizeOf = (ring: Ring) => Math.abs(ring.reduce((sum, [x, y], i) => { const [nextX, nextY] = ring[(i + 1) % ring.length]; return sum + x * nextY - nextX * y; }, 0) / 2) * Math.cos((ring[0][1] * Math.PI) / 180);

/** A point well inside the largest part of an area, as [longitude, latitude]. The plain average can lie outside, for example in a bay. */
export function middleOf(rings: Ring[]): [number, number] | null {
  const ring = rings.filter(item => item.length > 2).sort((a, b) => sizeOf(b) - sizeOf(a))[0];
  if (!ring) return null;
  const heights = ring.map(point => point[1]), low = Math.min(...heights), high = Math.max(...heights);
  let best: [number, number] | null = null, widest = 0;
  // Lines from west to east near the middle. The longest piece of them that lies inside holds the point.
  for (const part of [.5, .42, .58, .34, .66]) {
    const y = low + (high - low) * part, cuts: number[] = [];
    ring.forEach(([x, from], i) => { const [nextX, to] = ring[(i + 1) % ring.length]; if ((from > y) !== (to > y)) cuts.push(x + (y - from) / (to - from) * (nextX - x)); });
    cuts.sort((a, b) => a - b);
    for (let i = 0; i + 1 < cuts.length; i += 2) if (cuts[i + 1] - cuts[i] > widest * 1.25) { widest = cuts[i + 1] - cuts[i]; best = [(cuts[i] + cuts[i + 1]) / 2, y]; }
  }
  return best;
}

/** Whether a point lies inside an area with several parts. */
export const holds = (rings: Ring[], [lng, lat]: [number, number]) => rings.reduce((inside, ring) => ring.reduce((found, [x, y], i) => {
  const [nextX, nextY] = ring[(i + 1) % ring.length];
  return (y > lat) !== (nextY > lat) && lng < x + (lat - y) / (nextY - y) * (nextX - x) ? !found : found;
}, inside), false);

/** A search in Google News for a place, fires and the days around one day. It is only a link: nothing is fetched from there. */
export function newsSearch(place: string, first: string, last: string): string {
  return `https://www.google.com/search?${new URLSearchParams({ tbm: 'nws', hl: 'en', q: `"${place}" (wildfire OR "forest fire" OR "stubble burning" OR "farm fires") after:${first} before:${last}` })}`;
}
