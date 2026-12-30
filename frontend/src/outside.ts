import { useEffect, useRef } from 'react';

let quiet = false;
/** For a press that the page makes itself, as the tour does. It closes nothing. */
export function quietly(act: () => void): void { quiet = true; try { act(); } finally { quiet = false; } }

/** Closes something that lies on top of the page: with Escape, or with a tap or click outside it. That tap does nothing else.
 *  A tap on the card of the tour is none either, because the tour goes on while something is open.
 *  Dragging, as on the map, is no tap, so it leaves the panel open. `inside` says whether a place still belongs to the panel, and `through` which places take the tap all the same. */
export function closeOutside(inside: (place: Node) => boolean, close: () => void, through?: (place: Node) => boolean): () => void {
  let from: [number, number] | null = null;
  const down = (event: PointerEvent) => { from = [event.clientX, event.clientY]; };
  const click = (event: MouseEvent) => {
    const place = event.target as Node; if (quiet || !place.isConnected || inside(place) || place.parentElement?.closest('.tour')) return;
    if (from && Math.hypot(event.clientX - from[0], event.clientY - from[1]) > 8) return;
    if (!through?.(place)) { event.preventDefault(); event.stopPropagation(); }
    close();
  };
  const key = (event: KeyboardEvent) => { if (event.key === 'Escape') { event.stopPropagation(); close(); } };
  document.addEventListener('pointerdown', down, true); document.addEventListener('click', click, true); document.addEventListener('keydown', key, true);
  return () => { document.removeEventListener('pointerdown', down, true); document.removeEventListener('click', click, true); document.removeEventListener('keydown', key, true); };
}
/** The same for a panel with a box of its own. */
export function useOutside<T extends HTMLElement>(open: boolean, close: () => void) {
  const box = useRef<T>(null), latest = useRef(close); latest.current = close;
  useEffect(() => open ? closeOutside(place => Boolean(box.current?.contains(place)), () => latest.current()) : undefined, [open]);
  return box;
}
