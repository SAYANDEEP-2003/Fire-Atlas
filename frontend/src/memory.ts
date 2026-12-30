/** What the server already said, so that a page that was open before opens at once. A question on its way is shared by everybody who asks it. */

interface Kept { refresh: number; at: number; data?: unknown; going?: Promise<unknown>; stop: AbortController; users: number; ahead: boolean; tells: Set<(data: unknown) => void> }
export type Load = (address: string, signal: AbortSignal) => Promise<{ data: unknown; older: boolean }>;

const MOST = 150, LONGEST = 10 * 60_000;
/** Milliseconds until the server is asked again after it gave an older answer. It works the new one out meanwhile. */
const LATER = [4000, 12_000, 40_000];

export function makeMemory(load: Load, now = () => Date.now(), later: number[] = LATER) {
  const kept = new Map<string, Kept>();
  const fits = (entry: Kept | undefined, refresh: number) => entry && entry.refresh === refresh && now() - entry.at < LONGEST ? entry : undefined;
  const renew = (address: string, entry: Kept, turn: number) => {
    if (turn >= later.length) return;
    setTimeout(() => {
      if (kept.get(address) !== entry) return;
      load(address, entry.stop.signal).then(answer => {
        if (answer.older) { renew(address, entry, turn + 1); return; }
        entry.data = answer.data; entry.at = now();
        entry.tells.forEach(tell => tell(answer.data));
      }).catch(() => undefined);                       // the older answer stays
    }, later[turn]);
  };
  const enter = (address: string, refresh: number, ahead: boolean): Kept => {
    const known = fits(kept.get(address), refresh);
    if (known) { kept.delete(address); kept.set(address, known); return known; }
    const entry: Kept = { refresh, at: now(), stop: new AbortController(), users: 0, ahead, tells: new Set() };
    kept.set(address, entry);
    for (const [old, item] of kept) { if (kept.size <= MOST) break; if (!item.users && item !== entry) kept.delete(old); }
    entry.going = load(address, entry.stop.signal).then(answer => {
      entry.data = answer.data; entry.going = undefined;
      if (answer.older) renew(address, entry, 0);
      return answer.data;
    }, error => { if (kept.get(address) === entry) kept.delete(address); throw error; });
    entry.going.catch(() => undefined);
    return entry;
  };
  return {
    /** The answer, if it is here already. */
    known: (address: string | null, refresh: number) => address ? fits(kept.get(address), refresh)?.data : undefined,
    /** Ask for something that will probably be needed next. */
    ahead: (addresses: string[], refresh: number) => { for (const address of addresses) enter(address, refresh, true); },
    /** Ask, and hear of a newer answer later. `leave` ends it, and stops the question when nobody else waits for it. */
    ask: (address: string, refresh: number, tell: (data: unknown) => void) => {
      const entry = enter(address, refresh, false);
      entry.users++; entry.tells.add(tell);
      return { data: entry.data, going: entry.going, leave: () => {
        entry.users--; entry.tells.delete(tell);
        if (!entry.users && entry.going && !entry.ahead) { entry.stop.abort(); if (kept.get(address) === entry) kept.delete(address); }
      } };
    },
  };
}
