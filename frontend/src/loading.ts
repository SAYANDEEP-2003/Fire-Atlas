/** Files that load once, tried again when a connection fails for a moment, and the thin line that shows that something is on its way. */
import { useEffect, useState } from 'react';
import { SERVER } from './server';

const asked = new Map<string, Promise<unknown>>();
const wait = (time: number) => new Promise(done => setTimeout(done, time));
let open = 0;
const watchers = new Set<(open: number) => void>();
/** Counts the requests that the reader waits for. Call it with 1 at the start and with -1 at the end. */
export const waiting = (step: 1 | -1) => { open += step; watchers.forEach(watcher => watcher(open)); };

/** Runs something once for the whole visit. It is tried three times, and a later call tries again. */
export function once<T>(name: string, load: () => Promise<T>, quiet = false): Promise<T> {
  let going = asked.get(name) as Promise<T> | undefined;
  if (!going) {
    going = (async () => {
      if (!quiet) waiting(1);
      try {
        for (let turn = 0; ; turn++) try { return await load(); } catch (error) { if (turn > 1) throw error; await wait(500 + turn * 1200); }
      } finally { if (!quiet) waiting(-1); }
    })();
    asked.set(name, going);
    going.catch(() => asked.delete(name));
  }
  return going;
}
/** A JSON file of the app itself. */
export const file = <T,>(address: string, quiet = false) => once<T>(address, async () => {
  const answer = await fetch(address);
  if (!answer.ok) throw new Error('This part of the page could not load. Check the connection, then open the tab again.');
  return answer.json() as Promise<T>;
}, quiet);

export interface CountryMap { type: 'FeatureCollection'; features: { type: 'Feature'; properties: { code: string; name: string }; geometry: { type: 'MultiPolygon'; coordinates: [number, number][][][] } }[] }
export const countryMap = () => file<CountryMap>(`${SERVER}/reference/countries.geojson`, true);

/** Whether something is on its way. It waits a moment, so that the line does not flicker. */
export function useLoading(): boolean {
  const [busy, setBusy] = useState(false);
  useEffect(() => {
    let timer = 0;
    const watch = (now: number) => { clearTimeout(timer); timer = window.setTimeout(() => setBusy(now > 0), now ? 250 : 120); };
    watchers.add(watch); watch(open);
    return () => { clearTimeout(timer); watchers.delete(watch); };
  }, []);
  return busy;
}
