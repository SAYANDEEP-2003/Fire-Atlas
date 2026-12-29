/**
 * The fire on the map, one piece of the globe at a time.
 *
 * Only the pieces that face the reader are asked for, in the detail that their size on the screen allows. When the
 * reader turns away before an answer comes, its request is cancelled. Pieces that came are kept until the question changes.
 */
export type Level = 'far' | 'near' | 'spots';
export interface PieceName { level: Level; row: number; column: number }
/** What the reader sees: the middle of the view, how many degrees it reaches from there, and its edges once the map is flat. */
export interface Sight { zoom: number; lng: number; lat: number; reach: number; edges?: [west: number, south: number, east: number, north: number] }
export type FarRow = [longitude: number, latitude: number, modis: number, viirs: number, harmonized: number];
export type NearRow = [hexagon: string, modis: number, viirs: number, harmonized: number];
export type SpotRow = [longitude: number, latitude: number, satellite: number, power: number | null, day: number, minute: number, confidence: number, night: number, one: number];
export interface Answer { level: Level; rows: unknown[][]; shown_of?: number; exact?: boolean }
export interface Fire { far: FarRow[]; near: NearRow[]; spots: SpotRow[]; shownOf: number }

export const DEGREES: Record<Level, number> = { far: 30, near: 10, spots: 2 };
/** From these zooms on, the honeycomb and the single hot spots are loaded. Both fade in a little later. */
export const NEAR_FROM = 4.3, SPOTS_FROM = 6.2;
const MOST_KEPT = 400, AT_ONCE = 6, RAD = Math.PI / 180;

/** How many degrees of the Earth lie between two places. */
export function apart(lng1: number, lat1: number, lng2: number, lat2: number): number {
  const a = Math.sin((lat2 - lat1) * RAD / 2) ** 2 + Math.cos(lat1 * RAD) * Math.cos(lat2 * RAD) * Math.sin((lng2 - lng1) * RAD / 2) ** 2;
  return 2 * Math.asin(Math.min(1, Math.sqrt(a))) / RAD;
}
/** How far the view reaches from its middle, in degrees: from the zoom and the size of the map on the screen. The horizon hides the rest. */
export function reachOf(zoom: number, lat: number, wide: number, high: number): number {
  const pixels = 512 * 2 ** zoom / 360 / Math.max(.17, Math.cos(lat * RAD)), corner = Math.hypot(wide, high) / 2;
  const share = corner / pixels * RAD;
  return share >= 1 ? 80 : Math.min(80, Math.asin(share) / RAD * 1.08);
}
export const levelsAt = (zoom: number): Level[] => zoom < NEAR_FROM ? ['far'] : zoom < SPOTS_FROM ? ['far', 'near'] : ['near', 'spots'];

/** The pieces of one size that are in sight, the nearest to the middle first. `inside` leaves out pieces that a chosen place does not touch. */
export function inSight(level: Level, sight: Sight, inside?: [number, number, number, number] | null): PieceName[] {
  const size = DEGREES[level], found: (PieceName & { far: number })[] = [], rows = 180 / size, columns = 360 / size;
  const add = (row: number, column: number) => {
    column = (column % columns + columns) % columns;
    const west = column * size - 180, south = row * size - 90;
    if (inside && !(south < inside[3] && south + size > inside[1] && [-360, 0, 360].some(turn => west + turn < inside[2] && west + size + turn > inside[0]))) return;
    let far = Infinity;
    if (Math.abs(((sight.lng - west) % 360 + 360) % 360) <= size && sight.lat >= south && sight.lat <= south + size) far = 0;
    else for (let i = 0; i <= 6; i++) for (let k = 0; k <= 6; k++) if (i % 6 === 0 || k % 6 === 0) far = Math.min(far, apart(sight.lng, sight.lat, west + size * i / 6, south + size * k / 6));
    if ((sight.edges || far <= sight.reach) && !found.some(item => item.row === row && item.column === column)) found.push({ level, row, column, far });
  };
  const { edges } = sight;
  if (edges) for (let row = Math.max(0, Math.floor((edges[1] + 90) / size)); row <= Math.min(rows - 1, Math.floor((edges[3] + 90) / size)); row++)
    for (let column = Math.floor((edges[0] + 180) / size), end = Math.min(column + columns - 1, Math.floor((edges[2] + 180) / size)); column <= end; column++) add(row, column);
  else for (let row = 0; row < rows; row++) for (let column = 0; column < columns; column++) add(row, column);
  return found.sort((a, b) => a.far - b.far).map(({ far: _, ...name }) => name);
}

const keyOf = ({ level, row, column }: PieceName) => `${level}/${row}/${column}`;
/** Asks for the pieces in sight, a few at a time, and says when the picture changed. */
export class Pieces {
  private kept = new Map<string, Answer>();
  private going = new Map<string, AbortController>();
  private line: PieceName[] = [];
  private pause = 0;
  private wanted = new Set<string>();

  private address: (name: PieceName) => string;
  private changed: (open: number, trouble: string | null) => void;
  private ask: typeof fetch;

  constructor(address: (name: PieceName) => string, changed: (open: number, trouble: string | null) => void, ask: typeof fetch = (input, init) => fetch(input, init)) {
    this.address = address; this.changed = changed; this.ask = ask;
  }

  look(sight: Sight, levels = levelsAt(sight.zoom), inside?: [number, number, number, number] | null): void {
    const names = levels.flatMap(level => inSight(level, sight, inside));
    this.wanted = new Set(names.map(keyOf));
    for (const [key, controller] of this.going) if (!this.wanted.has(key)) { this.going.delete(key); controller.abort(); }
    this.line = names.filter(name => !this.kept.has(keyOf(name)) && !this.going.has(keyOf(name)));
    this.next();
    this.changed(this.open, null);
  }
  get open(): number { return this.line.length + this.going.size; }

  private next(): void {
    while (this.going.size < AT_ONCE && this.line.length && !this.pause) void this.load(this.line.shift()!);
  }
  private async load(name: PieceName): Promise<void> {
    const key = keyOf(name), controller = new AbortController();
    this.going.set(key, controller);
    let trouble: string | null = null;
    try {
      const response = await this.ask(this.address(name), { signal: controller.signal });
      if (response.status === 429) {        // too many at once: wait as long as the server says, then go on
        this.line.unshift(name);
        this.pause = Number(setTimeout(() => { this.pause = 0; this.next(); }, 1000 * Math.min(20, Number(response.headers.get('Retry-After')) || 2)));
      } else {
        const body = await response.json().catch(() => null);
        if (!response.ok) throw new Error(typeof body?.detail === 'string' ? body.detail : 'This part of the map could not load.');
        this.kept.set(key, body as Answer);
        for (const old of this.kept.keys()) { if (this.kept.size <= MOST_KEPT) break; if (!this.wanted.has(old)) this.kept.delete(old); }
      }
    } catch (error) {
      if ((error as Error).name !== 'AbortError') trouble = error instanceof TypeError ? 'The map cannot reach Fire Atlas right now.' : (error as Error).message;
    }
    if (this.going.get(key) !== controller) return;   // the reader has turned away
    this.going.delete(key);
    this.next();
    this.changed(this.open, trouble);
  }
  /** Everything that has come so far. Hot spots only for the pieces in sight, because there can be very many. */
  fire(): Fire {
    const all: Fire = { far: [], near: [], spots: [], shownOf: 0 };
    for (const [key, answer] of this.kept) {
      if (answer.level === 'spots' && !this.wanted.has(key)) continue;
      const list = all[answer.level] as unknown[][];
      for (const row of answer.rows) list.push(row);
      if (answer.level === 'spots') all.shownOf += answer.shown_of ?? answer.rows.length;
    }
    return all;
  }
  stop(): void {
    clearTimeout(this.pause); this.line = []; this.wanted.clear();
    for (const controller of this.going.values()) controller.abort();
    this.going.clear();
  }
}
