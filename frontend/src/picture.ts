/** Saves a chart as a picture that explains itself: title, place, colours and source are part of it. */
import { INK } from './colors.ts';

export interface Key { label: string; colors: string[]; kind: 'dot' | 'ramp' | 'steps' | 'hatched' }
export interface Drawing { title: string; place: string; note: string; keys: Key[]; charts: { svg: string; width: number; height: number; head?: string }[]; made_up?: boolean }
const FONT = "system-ui, -apple-system, 'Segoe UI', Roboto, 'Helvetica Neue', Arial, sans-serif", EDGE = 28;

const safe = (text: string) => text.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');
/** Lines that fit a width, by a rough width of a letter, because a picture has no page to measure on. */
export function lines(text: string, width: number, size: number): string[] {
  const most = Math.max(12, Math.floor(width / (size * .54))), found: string[] = [];
  for (const word of text.split(/\s+/).filter(Boolean)) {
    const last = found.length - 1;
    if (last >= 0 && found[last].length + 1 + word.length <= most) found[last] += ` ${word}`; else found.push(word);
  }
  return found;
}

/** The whole picture as SVG. */
export function compose({ title, place, note, keys, charts, made_up }: Drawing): { svg: string; width: number; height: number } {
  const inside = Math.max(300, ...charts.map(chart => chart.width)), width = Math.round(inside + 2 * EDGE), parts: string[] = [];
  let y = EDGE;
  const write = (text: string, size: number, color: string, weight = 400, gap = 6) => { for (const line of lines(text, inside, size)) { y += size * 1.18; parts.push(`<text x="${EDGE}" y="${y.toFixed(1)}" font-size="${size}" font-weight="${weight}" fill="${color}">${safe(line)}</text>`); } y += gap; };
  if (made_up) write('Made-up data. These fires are invented and are not NASA observations.', 13, '#ffb35c', 700);
  write(title, 21, INK.strong, 700, 4);
  if (place) write(place, 14, INK.normal, 600, 3);
  if (note) write(note, 13, INK.quiet, 400, 10);
  for (const chart of charts) {
    if (chart.head) write(chart.head, 14, INK.normal, 600, 6);
    parts.push(`<g transform="translate(${EDGE} ${y.toFixed(1)})">${chart.svg}</g>`); y += chart.height + 14;
  }
  let x = 0;
  for (const key of keys) {
    const drawn = key.kind === 'ramp' ? 110 : key.kind === 'steps' ? 18 * key.colors.length : 14, wide = drawn + 8 + key.label.length * 6.9 + 20;
    if (x && x + wide > inside) { x = 0; y += 22; }
    const at = EDGE + x, name = `key${parts.length}`;
    if (key.kind === 'ramp') parts.push(`<linearGradient id="${name}">${key.colors.map((color, i) => `<stop offset="${(i / Math.max(1, key.colors.length - 1)).toFixed(3)}" stop-color="${safe(color)}"/>`).join('')}</linearGradient><rect x="${at}" y="${y}" width="${drawn}" height="12" rx="3" fill="url(#${name})"/>`);
    else if (key.kind === 'hatched') parts.push(`<g fill="#2c3b4e">${[0, 5, 10].map(up => `<rect x="${at}" y="${y + up}" width="14" height="2.500"/>`).join('')}</g>`);
    else key.colors.forEach((color, i) => parts.push(`<rect x="${at + 18 * i}" y="${y}" width="${key.kind === 'steps' ? 18 : 12}" height="12" rx="${key.kind === 'steps' ? 0 : 3}" fill="${safe(color)}"/>`));
    parts.push(`<text x="${at + drawn + 8}" y="${y + 10.500}" font-size="12.500" fill="${INK.normal}">${safe(key.label)}</text>`); x += wide;
  }
  if (keys.length) y += 26;
  write(made_up ? 'Fire Atlas, with made-up data' : 'Fire Atlas, from NASA FIRMS data. A detection is a satellite observation, not a separate fire.', 11.5, INK.quiet, 400, 0);
  const height = Math.round(y + EDGE * .8);
  return { width, height, svg: `<svg xmlns="http://www.w3.org/2000/svg" width="${width}" height="${height}" viewBox="0 0 ${width} ${height}" font-family="${FONT}"><rect width="${width}" height="${height}" fill="${INK.panel}"/>${parts.join('')}</svg>` };
}

const COLOR = /#[0-9a-f]{3,8}\b|rgba?\([^)]*\)/gi;
const colorsOf = (element: Element | null) => element?.getAttribute('style')?.match(COLOR) ?? [];
const words = (element: Element | null | undefined) => element?.textContent?.trim() ?? '';

/** Reads a panel of the page: its charts, or the calendar of all days with its years and months, and what the colours mean. */
export function read(panel: Element, place: string, made_up: boolean): Drawing | null {
  const write = new XMLSerializer(), charts: Drawing['charts'] = [], keys: Key[] = [];
  for (const box of panel.querySelectorAll('.chart')) {
    const svg = box.querySelector('svg'); if (!svg) continue;
    const copy = svg.cloneNode(true) as SVGSVGElement, width = Number(svg.getAttribute('width')), height = Number(svg.getAttribute('height'));
    copy.removeAttribute('style');
    charts.push({ svg: write.serializeToString(copy), width, height, head: words(box.parentElement?.querySelector(':scope > h3')) || undefined });
  }
  for (const grid of panel.querySelectorAll('.day-grid')) {
    const svg = grid.querySelector('svg')!, rows = Number(svg.getAttribute('viewBox')!.split(' ')[3]), width = 1040, height = rows * 17, left = 42, wide = (width - left) / 366;
    const copy = svg.cloneNode(true) as SVGSVGElement;
    for (const name of [...copy.getAttributeNames()].filter(name => name !== 'viewBox' && name !== 'preserveAspectRatio')) copy.removeAttribute(name);
    copy.setAttribute('x', String(left)); copy.setAttribute('y', '20'); copy.setAttribute('width', String(width - left)); copy.setAttribute('height', String(height));
    const starts = [0, 31, 60, 91, 121, 152, 182, 213, 244, 274, 305, 335];
    const months = [...grid.querySelectorAll('.day-grid-months span')].map(words).filter(Boolean).map((name, i) => `<text x="${(left + starts[i] * wide).toFixed(1)}" y="12" font-size="12" fill="${INK.quiet}">${safe(name)}</text>`);
    const years = [...grid.querySelectorAll('.day-grid-years button')].map((item, i) => `<text x="0" y="${20 + i * 17 + 12}" font-size="12" fill="${INK.normal}">${safe(words(item))}</text>`);
    charts.push({ svg: months.join('') + years.join('') + write.serializeToString(copy), width, height: height + 24 });
  }
  if (!charts.length) return null;
  const known = new Set<string>();
  for (const item of panel.querySelectorAll('.legend > span')) { const label = words(item); if (label && !known.has(label)) { known.add(label); keys.push({ label, colors: colorsOf(item.querySelector('i')).slice(0, 1), kind: 'dot' }); } }
  for (const key of panel.querySelectorAll('.scale-key')) {
    const spans = [...key.children].filter(child => child.tagName === 'SPAN').map(words), steps = [...key.querySelectorAll('b')].flatMap(colorsOf), ramp = colorsOf(key.querySelector(':scope > i'));
    keys.push({ label: `${spans[0]} to ${spans[1]?.toLowerCase()}`, colors: steps.length ? steps : ramp, kind: steps.length ? 'steps' : 'ramp' });
    if (spans[2]) keys.push({ label: spans[2], colors: [], kind: 'hatched' });
  }
  return { title: words(panel.querySelector('h2')), note: words(panel.querySelector('.panel-head p')).replace(/\s*(?:Click|Tap) [^.]*\./g, ''), place, keys, charts, made_up };
}

export const fileName = (title: string, place: string) => `fire-atlas-${`${title} ${place}`.normalize('NFD').replace(/\p{M}/gu, '').toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '').slice(0, 80)}.png`;

/** Turns a panel into a PNG file and hands it to the browser as a download. */
export async function savePicture(panel: Element, place: string, made_up: boolean): Promise<void> {
  const drawing = read(panel, place, made_up); if (!drawing) return;
  const { svg, width, height } = compose(drawing), scale = width < 700 ? 3 : 2, image = new Image(), from = URL.createObjectURL(new Blob([svg], { type: 'image/svg+xml' }));
  try {
    await new Promise((done, failed) => { image.onload = done; image.onerror = failed; image.src = from; });
    const canvas = document.createElement('canvas'); canvas.width = width * scale; canvas.height = height * scale;
    canvas.getContext('2d')!.drawImage(image, 0, 0, canvas.width, canvas.height);
    const file = await new Promise<Blob | null>(done => canvas.toBlob(done, 'image/png')); if (!file) throw new Error('no picture');
    const link = document.createElement('a'), to = URL.createObjectURL(file);
    link.href = to; link.download = fileName(drawing.title, place); link.click();
    setTimeout(() => URL.revokeObjectURL(to), 20_000);
  } finally { URL.revokeObjectURL(from); }
}
