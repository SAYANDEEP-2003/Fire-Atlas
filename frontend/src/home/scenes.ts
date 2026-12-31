/** The moving pictures of the Home page. Every scene is drawn from one number, how far the reader has scrolled, so it runs both ways. */
import { RAMPS, SERIES, rampColor, share } from '../colors.ts';
import { FIRE, LAKES, RIVERS } from './spots.ts';

type Ctx = CanvasRenderingContext2D;
export type Ring = [number, number][];
/** `at` is how far through its year a day is, from 0 to 1, and `day` counts the days since 1970. */
export interface DayLight { year: number; at: number; day: number; color: string }
/** A line on the ball, with its middle and how far it reaches from there, so that lines behind the Earth are skipped. */
export interface Line { at: Float32Array; middle: [number, number, number]; reach: number }
export interface World { rings: Line[]; lakes: Line[]; rivers: Line[]; days: DayLight[];
  /** The years of the innermost and the outermost ring. */
  first: number; last: number;
  /** Stretches without data, as years with a fraction: older years that are not loaded yet, and gaps. */
  blank: [number, number][] }

const RAD = Math.PI / 180, TURN = Math.PI * 2;
export const clamp = (value: number, low = 0, high = 1) => Math.min(high, Math.max(low, value));
export const ease = (value: number) => { const t = clamp(value); return t * t * (3 - 2 * t); };
const mix = (a: number, b: number, t: number) => a + (b - a) * t;
const onBall = (lon: number, lat: number): [number, number, number] => [Math.cos(lat * RAD) * Math.sin(lon * RAD), Math.sin(lat * RAD), Math.cos(lat * RAD) * Math.cos(lon * RAD)];
/** The same "random" numbers every time, so that a picture does not jump when it is drawn again. */
const dice = (seed: number) => { const x = Math.sin(seed * 127.1) * 43758.5453; return x - Math.floor(x); };

const asLine = (at: Float32Array): Line => {
  let [x, y, z] = [0, 0, 0]; for (let i = 0; i < at.length; i += 3) { x += at[i]; y += at[i + 1]; z += at[i + 2]; }
  const long = Math.hypot(x, y, z) || 1, middle: [number, number, number] = [x / long, y / long, z / long]; let least = 1;
  for (let i = 0; i < at.length; i += 3) least = Math.min(least, at[i] * middle[0] + at[i + 1] * middle[1] + at[i + 2] * middle[2]);
  return { at, middle, reach: Math.sqrt(Math.max(0, 1 - least * least)) + (least < 0 ? 1 : 0) };
};
/** The fine outlines, in steps of a hundredth of a degree. */
export interface Fine { land: number[][]; lakes: number[][]; rivers: number[][] }
export const fineLines = (fine: Fine) => {
  const open = (list: number[][]) => list.map(steps => { const made = new Float32Array(steps.length / 2 * 3); let x = 0, y = 0; for (let i = 0, k = 0; i < steps.length; i += 2) { x += steps[i]; y += steps[i + 1]; const spot = onBall(x / 100, y / 100); made[k++] = spot[0]; made[k++] = spot[1]; made[k++] = spot[2]; } return asLine(made); });
  return { rings: open(fine.land), lakes: open(fine.lakes), rivers: open(fine.rivers) };
};
/** Quiet days stay dark, so that the fire seasons stand out. */
const dayColor = (part: number) => { const [r, g, b] = rampColor(RAMPS.ember.stops, .03 + .97 * part ** 1.35).match(/\d+/g)!.map(Number), seen = .55 + .45 * ease(part / .45); return `rgb(${Math.round(mix(22, r, seen))},${Math.round(mix(30, g, seen))},${Math.round(mix(42, b, seen))})`; };
/** Every year has a fixed ring, from the year in which the satellites' record begins. So the picture looks the same however many years are loaded. */
export function buildWorld(rings: Ring[], record: { first: string; values: (number | null)[] } | null, begin = '2000-11-01'): World {
  const thin = rings.filter(ring => ring.length > 8).map(ring => {
    const kept: number[] = []; let last: [number, number] | null = null;
    for (const [lon, lat] of ring) if (!last || Math.abs(lon - last[0]) + Math.abs(lat - last[1]) > .55) { kept.push(...onBall(lon, lat)); last = [lon, lat]; }
    return new Float32Array(kept);
  }).filter(ring => ring.length >= 12).map(asLine);
  const days: DayLight[] = [], blank: [number, number][] = []; let first = 0, last = 0;
  if (record) {
    const known = record.values.filter((value): value is number => value != null && value > 0).sort((a, b) => a - b), top = known[Math.floor(known.length * .985)] ?? 1;
    const start = Date.parse(record.first), place = (time: number): [number, number] => { const year = new Date(time).getUTCFullYear(); return [year, (time - Date.UTC(year, 0, 1)) / 86400000 / 366]; };
    let empty: number | null = Date.parse(begin) < start ? Date.parse(begin) : null;
    const close = (time: number) => { if (empty != null) blank.push([place(empty)[0] + place(empty)[1], place(time)[0] + place(time)[1]]); empty = null; };
    first = Math.min(place(start)[0], place(Date.parse(begin))[0]);
    record.values.forEach((value, i) => {
      const time = start + i * 86400000, [year, at] = place(time);
      last = year;
      if (value == null) { empty ??= time; return; }
      close(time);
      const part = value ? Math.min(1, share(value, top)) : 0;
      days.push({ year, at, day: time / 86400000, color: part ? dayColor(part) : '#16222f' });
    });
    close(start + (record.values.length - 1) * 86400000);
  }
  return { rings: thin, lakes, rivers, days, first, last, blank };
}

const lights = new Map<string, HTMLCanvasElement>();
/** A soft point of light, drawn once for each colour and then stamped. */
function light(color: string): HTMLCanvasElement {
  let made = lights.get(color);
  if (!made) {
    made = document.createElement('canvas'); made.width = made.height = 64;
    const paint = made.getContext('2d')!, glow = paint.createRadialGradient(32, 32, 0, 32, 32, 32);
    glow.addColorStop(0, '#fff6df'); glow.addColorStop(.14, color); glow.addColorStop(.42, `${color}55`); glow.addColorStop(1, `${color}00`);
    paint.fillStyle = glow; paint.fillRect(0, 0, 64, 64);
    lights.set(color, made);
  }
  return made;
}
const stamp = (ctx: Ctx, color: string, x: number, y: number, size: number, alpha: number) => {
  if (alpha <= .01 || size <= 0) return;
  ctx.globalAlpha = Math.min(1, alpha); ctx.drawImage(light(color), x - size, y - size, size * 2, size * 2);
};

interface Ball { x: number; y: number; r: number; lon: number; lat: number; alpha: number }
function turner(ball: Ball) {
  const [sl, cl, sp, cp] = [Math.sin(ball.lon * RAD), Math.cos(ball.lon * RAD), Math.sin(ball.lat * RAD), Math.cos(ball.lat * RAD)];
  return (x: number, y: number, z: number): [number, number, number] => { const a = x * cl - z * sl, b = x * sl + z * cl; return [a, y * cp - b * sp, y * sp + b * cp]; };
}
function stars(ctx: Ctx, w: number, h: number, time: number, drift: number) {
  ctx.fillStyle = '#dfe9f2';
  for (let i = 0; i < 230; i++) {
    const x = dice(i + 1) * w, y = ((dice(i + 500) * 1.3 - drift * (.05 + dice(i + 900) * .12)) % 1.3 + 1.3) % 1.3 * h - h * .15, size = .5 + dice(i + 1300) * 1.1;
    ctx.globalAlpha = (.18 + .5 * dice(i + 77)) * (.65 + .35 * Math.sin(time * (.4 + dice(i) * 1.3) + i)); ctx.fillRect(x, y, size, size);
  }
  ctx.globalAlpha = 1;
}
/** How fast the Earth turns, in degrees a second: once around in two and a half minutes, always, whatever the reader does. */
export const SPIN = 2.4;
/** The strength of the made-up fire on a flat map of the world, unpacked once. */
const field = (() => {
  const signs = 'ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/', made = new Uint8Array(FIRE.columns * (FIRE.rows + 1)); let at = 0;
  for (let i = 0; i < FIRE.packed.length; i++) { if (FIRE.packed[i] !== '-') { made[at++] = signs.indexOf(FIRE.packed[i]) * 4; continue; } const end = FIRE.packed.indexOf('.', i); at += Number(FIRE.packed.slice(i + 1, end)); i = end; }
  return made;
})();
/** From no colour over a deep red to a bright middle, as on a heat map. */
const GLOW = Array.from({ length: 256 }, (_, i) => { const part = i / 255, [r, g, b] = rampColor(RAMPS.ember.stops, .1 + .9 * part ** .95).match(/\d+/g)!.map(Number); return [r, g, b, 255 * .93 * ease(part / .56)]; });
let sheet: { canvas: HTMLCanvasElement; paint: Ctx; picture: ImageData; size: number; tilt: number; up: Float32Array; east: Float32Array; rim: Float32Array } | null = null;
/** Draws the density of the fire as one soft layer. Every point of the picture looks up which place on Earth it shows. */
function density(size: number, lon: number, lat: number): HTMLCanvasElement | null {
  if (!sheet || sheet.size !== size) {
    const canvas = document.createElement('canvas'); canvas.width = canvas.height = size; const paint = canvas.getContext('2d'); if (!paint) return null;
    sheet = { canvas, paint, picture: paint.createImageData(size, size), size, tilt: NaN, up: new Float32Array(size * size), east: new Float32Array(size * size), rim: new Float32Array(size * size) };
  }
  const { up, east, rim, picture, paint, canvas } = sheet, { columns, rows, step, south } = FIRE;
  if (Math.abs(sheet.tilt - lat) > .02 || Number.isNaN(sheet.tilt)) {
    const [sp, cp] = [Math.sin(lat * RAD), Math.cos(lat * RAD)]; sheet.tilt = lat;
    for (let i = 0, row = 0; row < size; row++) for (let col = 0; col < size; col++, i++) {
      const a = (col + .5) / size * 2 - 1, y = 1 - (row + .5) / size * 2, far = a * a + y * y; if (far >= 1) { rim[i] = 0; continue; }
      const c = Math.sqrt(1 - far), high = y * cp + c * sp, deep = c * cp - y * sp;
      rim[i] = Math.min(1, c * 5); up[i] = (Math.asin(high) / RAD - south) / step - .5; east[i] = Math.atan2(a, deep) / RAD / step;
    }
  }
  const paper = picture.data, shift = ((lon + 180) / step - .5 + columns * 3) % columns;
  for (let i = 0; i < rim.length; i++) {
    const to = i * 4 + 3, v = up[i]; if (!rim[i] || v < 0 || v >= rows - 1) { paper[to] = 0; continue; }
    let h = east[i] + shift; h = h < 0 ? h + columns : h >= columns ? h - columns : h;
    const r = v | 0, k = h | 0, fy = v - r, fx = h - k, next = k + 1 === columns ? 0 : k + 1, low = r * columns, top = low + columns;
    const value = (field[low + k] * (1 - fx) + field[low + next] * fx) * (1 - fy) + (field[top + k] * (1 - fx) + field[top + next] * fx) * fy;
    if (value < 1) { paper[to] = 0; continue; }
    const color = GLOW[value | 0]; paper[to - 3] = color[0]; paper[to - 2] = color[1]; paper[to - 1] = color[2]; paper[to] = color[3] * rim[i];
  }
  paint.putImageData(picture, 0, 0); return canvas;
}
const flat = (list: number[][]) => list.map(line => { const made: number[] = []; for (let i = 0; i < line.length; i += 2) made.push(...onBall(line[i] / 100, line[i + 1] / 100)); return asLine(new Float32Array(made)); });
const lakes = flat(LAKES), rivers = flat(RIVERS);

/** The Earth with soft, dense areas of fire on its land, and no fire on seas, lakes and large rivers. They are an illustration and show no real fire. */
function earth(ctx: Ctx, w: number, world: World, ball: Ball, time: number, sun: number, fire: number) {
  if (ball.alpha <= .01) return;
  const { x, y, r } = ball, turn = turner(ball), base = ctx.globalAlpha;
  const air = ctx.createRadialGradient(x, y, r * .97, x, y, r * 1.18);
  air.addColorStop(0, 'rgba(96,160,205,.46)'); air.addColorStop(.25, 'rgba(70,130,180,.17)'); air.addColorStop(1, 'rgba(60,120,170,0)');
  ctx.globalAlpha = ball.alpha; ctx.fillStyle = air; ctx.beginPath(); ctx.arc(x, y, r * 1.18, 0, TURN); ctx.fill();
  const [lx, ly] = [x + Math.cos(sun) * r * .55, y - Math.sin(sun) * r * .55], sea = ctx.createRadialGradient(lx, ly, r * .08, x, y, r * 1.02);
  sea.addColorStop(0, '#1d4260'); sea.addColorStop(.5, '#0f2538'); sea.addColorStop(1, '#070f18');
  ctx.fillStyle = sea; ctx.beginPath(); ctx.arc(x, y, r, 0, TURN); ctx.fill();
  const [mx, my, mz] = [Math.sin(ball.lon * RAD) * Math.cos(ball.lat * RAD), Math.sin(ball.lat * RAD), Math.cos(ball.lon * RAD) * Math.cos(ball.lat * RAD)], behind = (line: Line) => line.middle[0] * mx + line.middle[1] * my + line.middle[2] * mz < -line.reach;
  const [sl, cl, sp, cp] = [Math.sin(ball.lon * RAD), Math.cos(ball.lon * RAD), Math.sin(ball.lat * RAD), Math.cos(ball.lat * RAD)], fine = .55 / (ctx.getTransform?.().a || 1), path: number[] = [];
  const trace = (list: Line[]) => { ctx.beginPath(); for (const line of list) {
    if (behind(line)) continue; const ring = line.at;
    // Points closer together than half a dot of the screen change nothing, so they are left out.
    let front = false, count = 0, px = 1e9, py = 1e9;
    for (let i = 0; i < ring.length; i += 3) {
      const kx = ring[i], ky = ring[i + 1], kz = ring[i + 2], b0 = kx * sl + kz * cl, c = ky * sp + b0 * cp; let a = kx * cl - kz * sl, b = ky * cp - b0 * sp;
      if (c > 0) front = true; else { const far = Math.hypot(a, b) || 1; a /= far; b /= far; }
      const qx = x + a * r, qy = y - b * r; if (Math.abs(qx - px) + Math.abs(qy - py) < fine) continue;
      path[count++] = px = qx; path[count++] = py = qy;
    }
    if (!front || count < 6) continue;
    ctx.moveTo(path[0], path[1]); for (let i = 2; i < count; i += 2) ctx.lineTo(path[i], path[i + 1]); ctx.closePath();
  } };
  const land = ctx.createRadialGradient(lx, ly, r * .08, x, y, r * 1.02); land.addColorStop(0, '#4d7088'); land.addColorStop(.55, '#2c475b'); land.addColorStop(1, '#152330');
  trace(world.rings); ctx.fillStyle = land; ctx.fill(); ctx.strokeStyle = 'rgba(8,16,25,.75)'; ctx.lineWidth = Math.max(.5, r / 620); ctx.stroke();
  if (fire > 0) {
    // The colour is cut along the coast, so that none of it lies on the sea.
    const heat = density(w < 820 ? 320 : 480, ball.lon, ball.lat);
    if (heat) {
      ctx.save(); ctx.clip(); ctx.imageSmoothingEnabled = true; ctx.imageSmoothingQuality = 'high';
      ctx.globalAlpha = ball.alpha * fire; ctx.drawImage(heat, x - r, y - r, r * 2, r * 2);
      ctx.globalCompositeOperation = 'lighter'; ctx.globalAlpha = ball.alpha * fire * (.15 + .06 * Math.sin(time * .9)); ctx.drawImage(heat, x - r, y - r, r * 2, r * 2); ctx.restore();
    }
  }
  ctx.globalAlpha = ball.alpha; trace(world.lakes); ctx.fillStyle = '#10283c'; ctx.fill();
  ctx.beginPath();
  for (const { at: line, ...whole } of world.rivers) { if (behind({ at: line, ...whole })) continue; let on = false; for (let i = 0; i < line.length; i += 3) { const [a, b, c] = turn(line[i], line[i + 1], line[i + 2]); if (c < .05) { on = false; continue; } if (on) ctx.lineTo(x + a * r, y - b * r); else ctx.moveTo(x + a * r, y - b * r); on = true; } }
  ctx.strokeStyle = '#16354c'; ctx.lineWidth = Math.max(.7, r / 330); ctx.stroke();
  // Sunrise along the edge
  ctx.save(); ctx.globalCompositeOperation = 'lighter';
  for (let i = 0; i < 34; i++) { const off = (i - 16.5) / 16.5, angle = sun + off * .9, strength = (1 - off * off) ** 2; stamp(ctx, Math.abs(off) < .35 ? '#ffb066' : '#5f9fd0', x + Math.cos(angle) * r, y - Math.sin(angle) * r, r * .13 * (.35 + strength), ball.alpha * strength * .26); }
  ctx.restore(); ctx.globalAlpha = base;
}

const CRAFT = [{ name: 'Terra', over: 'no data after 30 Nov 2026', color: SERIES.modis, tilt: 28, phase: 0 }, { name: 'Aqua', color: SERIES.modis, tilt: -34, phase: 1.9 }, { name: 'Suomi NPP', over: 'no data after 1 Nov 2026', color: SERIES.viirs, tilt: 62, phase: 3.3 }, { name: 'NOAA-20', color: SERIES.viirs, tilt: -68, phase: 4.8 }];
/** Four satellites on their way over the poles, each lighting the strip of ground below it. */
function satellites(ctx: Ctx, ball: Ball, time: number, seen: number, words: boolean) {
  if (seen <= .01) return;
  const { x, y, r } = ball;
  CRAFT.forEach((craft, i) => {
    const show = ease(seen * 2.2 - i * .28); if (show <= 0) return;
    const angle = craft.phase + time * .34, tilt = craft.tilt * RAD, high = 1.27;
    const at = (t: number): [number, number, number] => [Math.cos(t) * Math.sin(tilt), Math.sin(t), Math.cos(t) * Math.cos(tilt)];
    // The path, fainter where it runs behind the Earth
    ctx.lineWidth = 1;
    for (let k = 0; k < 90; k++) {
      const [a, b, c] = at(k / 90 * TURN), [d, e] = at((k + 1) / 90 * TURN), hidden = c < 0 && Math.hypot(a, b) * high < 1;
      if (hidden) continue;
      ctx.globalAlpha = show * (c < 0 ? .1 : .3); ctx.strokeStyle = craft.color; ctx.beginPath(); ctx.moveTo(x + a * r * high, y - b * r * high); ctx.lineTo(x + d * r * high, y - e * r * high); ctx.stroke();
    }
    const [a, b, c] = at(angle);
    if (c < 0 && Math.hypot(a, b) * high < 1.03) return;
    const [sx, sy] = [x + a * r * high, y - b * r * high];
    if (c > -.05) {
      const [gx, gy] = [x + a * r, y - b * r], ahead = at(angle + .01), dir = Math.atan2(-(ahead[1] - b), ahead[0] - a) + Math.PI / 2, wide = r * .2;
      ctx.save(); ctx.globalCompositeOperation = 'lighter';
      const beam = ctx.createLinearGradient(sx, sy, gx, gy); beam.addColorStop(0, `${craft.color}aa`); beam.addColorStop(1, `${craft.color}18`);
      ctx.globalAlpha = show * .85; ctx.fillStyle = beam; ctx.beginPath(); ctx.moveTo(sx, sy); ctx.lineTo(gx + Math.cos(dir) * wide, gy + Math.sin(dir) * wide); ctx.lineTo(gx - Math.cos(dir) * wide, gy - Math.sin(dir) * wide); ctx.closePath(); ctx.fill();
      for (let k = -3; k <= 3; k++) stamp(ctx, craft.color, gx + Math.cos(dir) * wide * k / 3, gy + Math.sin(dir) * wide * k / 3, r * .06, show * .55);
      ctx.restore();
    }
    ctx.save(); ctx.globalAlpha = show; ctx.translate(sx, sy); ctx.rotate(.5 + i); const s = Math.max(4, r * .022);
    ctx.fillStyle = craft.color; ctx.fillRect(-s * 3, -s * .55, s * 2.1, s * 1.1); ctx.fillRect(s * .9, -s * .55, s * 2.1, s * 1.1); ctx.fillStyle = '#f3efe6'; ctx.fillRect(-s * .75, -s * .9, s * 1.5, s * 1.8); ctx.restore();
    if (words) { ctx.globalAlpha = show; ctx.fillStyle = '#f3efe6'; ctx.font = `600 ${Math.max(11, r * .05)}px "Archivo Variable", sans-serif`; ctx.textAlign = 'left'; ctx.fillText(craft.name, sx + s * 4, sy + s * 2.4);
      if (craft.over) { ctx.fillStyle = '#ff9a5c'; ctx.font = `500 ${Math.max(10.5, r * .038)}px "Archivo Variable", sans-serif`; ctx.fillText(craft.over, sx + s * 4, sy + s * 2.4 + Math.max(13, r * .052)); } }
  });
  ctx.globalAlpha = 1;
}

// One made-up fire, 3 km by 3 km of ground. MODIS looks at squares of 1 km, and VIIRS at squares of 375 m.
const burning = (x: number, y: number) => .9 / (1 + ((x - 1.18) ** 2 * 2.3 + (y - 1.62) ** 2 * 5)) + .8 / (1 + ((x - 1.95) ** 2 * 5 + (y - 1.42) ** 2 * 3.4)) > .87;
const hits = (n: number) => { const size = 3 / n, found: [number, number, number][] = []; for (let row = 0; row < n; row++) for (let col = 0; col < n; col++) { let inside = 0; for (let i = 0; i < 25; i++) if (burning((col + (i % 5 + .5) / 5) * size, (row + (Math.floor(i / 5) + .5) / 5) * size)) inside++; if (inside > (n > 3 ? 11 : 8)) found.push([col, row, inside / 25]); } return found; };
export const MODIS_HITS = hits(3), VIIRS_HITS = hits(8);

function groundView(ctx: Ctx, x: number, y: number, size: number, n: number, found: [number, number, number][], color: string, scan: number, alpha: number, words: [string, string], time: number) {
  const cell = size / n, line = scan * (n + 1);
  ctx.save(); ctx.globalAlpha = alpha; ctx.fillStyle = '#0c1826'; ctx.beginPath(); ctx.roundRect(x, y, size, size, 14); ctx.fill(); ctx.save(); ctx.clip();
  // The fire itself, the same on both sides
  for (let i = 0; i < 520; i++) { const a = dice(i + 5) * 3, b = dice(i + 3000) * 3; if (burning(a, b)) stamp(ctx, '#ff7a2a', x + a / 3 * size, y + b / 3 * size, size * .035, alpha * (.16 + .12 * Math.sin(time * 3 + i))); }
  ctx.globalAlpha = alpha * .5; ctx.strokeStyle = '#2f465c'; ctx.lineWidth = 1; ctx.beginPath();
  for (let i = 1; i < n; i++) { ctx.moveTo(x + i * cell, y); ctx.lineTo(x + i * cell, y + size); ctx.moveTo(x, y + i * cell); ctx.lineTo(x + size, y + i * cell); } ctx.stroke();
  for (const [col, row] of found) {
    const lit = ease(line - row - .6); if (lit <= 0) continue;
    ctx.globalAlpha = alpha * lit * .55; ctx.fillStyle = color; ctx.fillRect(x + col * cell + 1, y + row * cell + 1, cell - 2, cell - 2);
    ctx.globalAlpha = alpha * lit; ctx.strokeStyle = color; ctx.lineWidth = 2; ctx.strokeRect(x + col * cell + 1.5, y + row * cell + 1.5, cell - 3, cell - 3);
  }
  if (scan > 0 && scan < 1) { const at = y + scan * size * 1.1, glow = ctx.createLinearGradient(0, at - size * .28, 0, at); glow.addColorStop(0, `${color}00`); glow.addColorStop(1, `${color}77`); ctx.globalAlpha = alpha; ctx.fillStyle = glow; ctx.fillRect(x, at - size * .28, size, size * .28); ctx.fillStyle = '#fff6df'; ctx.fillRect(x, at - 1.5, size, 2); }
  ctx.restore();
  const count = found.filter(([, row]) => line - row > 1).length;
  ctx.globalAlpha = alpha; ctx.textAlign = 'left'; ctx.fillStyle = color; ctx.font = `700 ${size * .085}px "Archivo Variable", sans-serif`; ctx.fillText(words[0], x, y - size * .055);
  ctx.fillStyle = '#8c9bab'; ctx.font = `400 ${Math.max(11, size * .05)}px "Archivo Variable", sans-serif`; ctx.textAlign = 'right'; ctx.fillText(words[1], x + size, y - size * .055);
  ctx.textAlign = 'left'; ctx.fillStyle = '#f3efe6'; ctx.font = `700 ${size * .17}px "Archivo Variable", sans-serif`; ctx.fillText(String(count), x, y + size * 1.19);
  const wide = ctx.measureText(String(count)).width; ctx.fillStyle = '#c2cad4'; ctx.font = `400 ${Math.max(12, size * .06)}px "Archivo Variable", sans-serif`; ctx.fillText(count === 1 ? 'hot spot' : 'hot spots', x + wide + size * .04, y + size * 1.19);
  ctx.restore();
}

/** Purple MODIS lights and green VIIRS lights flow together. Each group of green ones becomes one, and both sides end up alike. */
function oneScale(ctx: Ctx, x: number, y: number, size: number, u: number, alpha: number, time: number) {
  const together = ease((u - .22) / .34), meet = ease((u - .58) / .3), rows = 3, each = 3, gap = size * .15;
  const place = (side: number, i: number): [number, number] => [x + (side - .5) * size * mix(1.02, 0, meet) + (i % each - 1) * gap, y + (Math.floor(i / each) - (rows - 1) / 2) * gap];
  ctx.save(); ctx.globalCompositeOperation = 'lighter';
  for (let i = 0; i < rows * each; i++) {
    const [mx, my] = place(0, i), [vx, vy] = place(1, i), sway = Math.sin(time * 1.3 + i) * 2;
    stamp(ctx, SERIES.modis, mx, my + sway, size * .052, alpha * (1 - together)); stamp(ctx, SERIES.harmonized, mx, my + sway, size * .06, alpha * together);
    for (let k = 0; k < 4; k++) {
      const angle = k / 4 * TURN + .6 + i + time * .15, far = gap * .3 * (1 - together);
      stamp(ctx, SERIES.viirs, vx + Math.cos(angle) * far, vy + Math.sin(angle) * far, size * .036, alpha * (1 - together));
    }
    stamp(ctx, SERIES.harmonized, vx, vy, size * .06, alpha * together);
  }
  ctx.restore();
  const label = (text: string, at: number, color: string, show: number) => { ctx.globalAlpha = alpha * show; ctx.fillStyle = color; ctx.textAlign = 'center'; ctx.font = `700 ${size * .058}px "Archivo Variable", sans-serif`; ctx.fillText(text, at, y - gap * 2.05); };
  label('MODIS', x - size * .51 * (1 - meet), SERIES.modis, 1 - meet * 1.6 > 0 ? 1 - meet * 1.6 : 0); label('VIIRS', x + size * .51 * (1 - meet), SERIES.viirs, Math.max(0, 1 - meet * 1.6)); label('One scale', x, '#ff9a5c', ease((meet - .55) / .4));
  ctx.globalAlpha = 1;
}

const MONTH_LETTERS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
/** The ring with every day in it, painted once for each size. The scene then shows as much of it as has been told. */
let drum: { world: World; size: number; sheet: HTMLCanvasElement } | null = null;
const spin = (when: number) => (when % 1) * TURN - Math.PI / 2;
function wholeRing(world: World, size: number, inner: number, step: number) {
  if (drum?.world === world && drum.size === size) return drum;
  const sheet = document.createElement('canvas'); sheet.width = sheet.height = size * 2; const paint = sheet.getContext('2d')!, thick = step * .43;
  paint.translate(size, size);
  // A thin line where nothing is loaded. It is no day, and it says nothing about fire.
  paint.strokeStyle = '#1b2a39'; paint.lineWidth = Math.max(1, step * .12);
  for (const [from, to] of world.blank) {
    paint.beginPath();
    for (let k = 0, steps = Math.max(1, Math.ceil((to - from) * 120)); k <= steps; k++) { const year = mix(from, to, k / steps), r = inner + (year - world.first + .5) * step; paint.lineTo(Math.cos(spin(year)) * r, Math.sin(spin(year)) * r); }
    paint.stroke();
  }
  // Each day is a small tile that follows the curve, a little wider than a day, so that no gap shows between two of them.
  for (const day of world.days) {
    const r = inner + (day.year - world.first + day.at + .5) * step, from = spin(day.at) - .0014, to = from + TURN / 366 + .0028, [a, b, c, d] = [Math.cos(from), Math.sin(from), Math.cos(to), Math.sin(to)];
    paint.fillStyle = day.color; paint.beginPath(); paint.moveTo(a * (r - thick), b * (r - thick)); paint.lineTo(a * (r + thick), b * (r + thick)); paint.lineTo(c * (r + thick), d * (r + thick)); paint.lineTo(c * (r - thick), d * (r - thick)); paint.fill();
  }
  return drum = { world, size, sheet };
}
/** Every day of the record: a ring for each year, from the inside out, and January on top. */
function rings(ctx: Ctx, world: World, x: number, y: number, size: number, part: number, alpha: number) {
  if (alpha <= .01 || !world.days.length) return;
  const count = world.last - world.first + 1, inner = size * .31, step = (size * .89 - inner) / (count + .5), shown = Math.floor(world.days.length * part);
  const dense = ctx.getTransform?.().a || 1, wide = Math.max(8, Math.round(size * dense)), scale = wide / size, { sheet } = wholeRing(world, wide, inner * scale, step * scale);
  const day = world.days[Math.max(0, shown - 1)], now = shown ? day.year + day.at + 1 / 366 : world.first, turnAt = (when: number, more = .5): [number, number] => { const r = inner + (when - world.first + more) * step; return [x + Math.cos(spin(when)) * r, y + Math.sin(spin(when)) * r]; };
  ctx.save();
  // The warmth around the ring grows with it.
  const edge = inner + (now - world.first + .5) * step, warm = ctx.createRadialGradient(x, y, edge * .86, x, y, edge * 1.32);
  warm.addColorStop(0, 'rgba(255,122,44,.2)'); warm.addColorStop(.4, 'rgba(255,122,44,.13)'); warm.addColorStop(1, 'rgba(255,122,44,0)');
  ctx.globalAlpha = alpha; ctx.fillStyle = warm; ctx.beginPath(); ctx.arc(x, y, edge * 1.32, 0, TURN); ctx.arc(x, y, inner + step * .5, 0, TURN, true); ctx.fill();
  // The months, as fine lines behind the days.
  ctx.globalAlpha = alpha * .5; ctx.strokeStyle = '#1d2c3c'; ctx.lineWidth = 1; ctx.beginPath();
  for (let i = 0; i < 12; i++) { const angle = i / 12 * TURN - Math.PI / 2; ctx.moveTo(x + Math.cos(angle) * inner, y + Math.sin(angle) * inner); ctx.lineTo(x + Math.cos(angle) * size * .93, y + Math.sin(angle) * size * .93); }
  ctx.stroke();
  // Everything inside the last turn has been told. The edge runs along the days like the groove of a record.
  ctx.save(); ctx.beginPath();
  for (let k = 0; k <= 180; k++) ctx.lineTo(...turnAt(now - 1 + k / 180, 1));
  if (part >= 1) ctx.arc(x, y, size, 0, TURN);
  ctx.closePath(); ctx.clip();
  ctx.globalAlpha = alpha; ctx.drawImage(sheet, x - size, y - size, size * 2, size * 2);
  ctx.restore();
  if (shown > 0 && part < 1) {
    const [hx, hy] = turnAt(now); ctx.globalCompositeOperation = 'lighter';
    for (let i = 1; i < 26 && shown > i * 3; i++) { const old = world.days[shown - i * 3], [ox, oy] = turnAt(old.year + old.at); stamp(ctx, '#ff8a3d', ox, oy, step * 1.5, alpha * .3 * (1 - i / 26)); }
    stamp(ctx, '#ffb066', hx, hy, size * .1, alpha); ctx.globalCompositeOperation = 'source-over';
  }
  ctx.globalAlpha = alpha; ctx.textAlign = 'center'; ctx.textBaseline = 'middle'; ctx.fillStyle = '#9fb0c0'; ctx.font = `500 ${Math.max(10, size * .038)}px "Archivo Variable", sans-serif`;
  MONTH_LETTERS.forEach((name, i) => { const angle = (i + .5) / 12 * TURN - Math.PI / 2; ctx.fillText(name, x + Math.cos(angle) * size, y + Math.sin(angle) * size); });
  ctx.fillStyle = '#f3efe6'; ctx.font = `720 ${size * .19}px "Archivo Variable", sans-serif`; ctx.fillText(String(day.year), x, y - size * .015);
  ctx.fillStyle = '#8c9bab'; ctx.font = `400 ${Math.max(11, size * .044)}px "Archivo Variable", sans-serif`; ctx.fillText(`${Math.max(1, shown).toLocaleString('en')} days`, x, y + size * .125);
  ctx.restore();
}

/** Phones and upright tablets show the picture above the words. The style sheet asks the same question. A phone held sideways has both side by side. */
export const upright = (w: number, h: number) => w <= 820 ? h > w * .75 : w <= 1100 && h > w;

/** Where the Earth stands in each scene. Between two scenes it glides from one place to the next, and it never stops turning. */
function balls(w: number, h: number, stacked: boolean): Omit<Ball, 'lon'>[] {
  const narrow = stacked, small = Math.min(w, h), x = narrow ? w / 2 : w * .69, y = narrow ? h * .33 : h * .53;
  return [
    { x, y: narrow ? h * .31 : h * .54, r: narrow ? Math.min(w * .42, h * .25) : Math.min(h * .41, w * .27), lat: 16, alpha: 1 },
    { x: narrow ? w * .5 : w * .82, y: narrow ? h * .2 : h * .62, r: narrow ? Math.min(w * .72, h * .4) : Math.min(h * .72, w * .42), lat: 24, alpha: 1 },
    { x, y, r: narrow ? small * .31 : Math.min(h * .31, w * .2), lat: 14, alpha: 1 },
    { x, y, r: small * 1.7, lat: 22, alpha: 0 }, { x, y, r: small * 1.7, lat: 22, alpha: 0 }, { x, y, r: small * 1.7, lat: 22, alpha: 0 },
  ];
}
export const SCENES = 6;

/** Draws the page's stage. `scene` is 0 to 5, and `u` runs from 0 to 1 while that scene stands. Gives back where the Earth is, for its label. */
export function drawStage(ctx: Ctx, w: number, h: number, world: World, scene: number, u: number, time: number, stacked = upright(w, h)) {
  ctx.globalAlpha = 1; ctx.clearRect(0, 0, w, h);
  const back = ctx.createLinearGradient(0, 0, 0, h); back.addColorStop(0, '#04070c'); back.addColorStop(1, '#0a1420'); ctx.fillStyle = back; ctx.fillRect(0, 0, w, h);
  stars(ctx, w, h, time, scene + u);
  const all = balls(w, h, stacked), to = all[scene], from = all[Math.max(0, scene - 1)], glide = scene ? ease(u / .42) : 1;
  const ball: Ball = { x: mix(from.x, to.x, glide), y: mix(from.y, to.y, glide), r: mix(from.r, to.r, scene === 3 ? glide * glide : glide), lon: 40 - time * SPIN, lat: mix(from.lat, to.lat, glide), alpha: mix(from.alpha, to.alpha, scene === 3 ? ease(u / .26) : glide) };
  earth(ctx, w, world, ball, time, scene === 1 ? mix(.95, 2.2, glide) : scene === 2 ? mix(2.2, .75, glide) : scene ? .75 : .95, scene < 2 ? 1 : scene === 2 ? mix(1, .75, glide) : 1 - ease(u * 3));
  if (scene === 2 || (scene === 3 && u < .25)) satellites(ctx, ball, time, scene === 2 ? clamp((u - .22) / .3) : (1 - u * 4) * ball.alpha, w >= 560);
  const narrow = stacked;
  if (scene === 3 || (scene === 4 && u < .2)) {
    const show = scene === 3 ? ease((u - .2) / .16) : 1 - ease(u / .18), size = narrow ? Math.min(w * .41, h * .3) : Math.min(h * .4, w * .235), gap = size * .16, x = narrow ? (w - size * 2 - gap) / 2 : w * .97 - size * 2 - gap, y = narrow ? h * .17 : (h - size) / 2 + 6;
    const scan = scene === 3 ? clamp((u - .36) / .34) : 1;
    groundView(ctx, x, y, size, 3, MODIS_HITS, SERIES.modis, scan, show, ['MODIS', '1 km squares'], time);
    groundView(ctx, x + size + gap, y, size, 8, VIIRS_HITS, SERIES.viirs, scan, show, ['VIIRS', '375 m squares'], time);
  }
  // On a small phone the ring gets the room that its words leave: they need about 280 pixels below it.
  const bx = narrow ? w / 2 : w * .71, room = (h - 280) / 2, by = narrow ? scene === 5 ? Math.min(h * .34, room) : h * .34 : h * .53;
  if (scene === 4) oneScale(ctx, bx, by, narrow ? Math.min(w * .62, h * .42) : Math.min(h * .74, w * .355), u, ease((u - .1) / .14) * (1 - ease((u - .93) / .07)), time);
  if (scene === 5) rings(ctx, world, bx, by, narrow ? Math.min(w * .42, h * .27, room - 8) : Math.min(h * .41, w * .25), clamp((u - .1) / .72), ease(u / .1));
  ctx.globalAlpha = 1;
  return ball;
}
