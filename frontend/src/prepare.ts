/** Makes the files of the page Downloads ready, so that a click only saves them. */
import { patient } from './patient.ts';

/** `long`: a file that can be larger than the memory of a page. */
export interface Wanted { to: string; long?: boolean }
/** Where a file can be saved from, and its size. A place can have too many hot spots to list each one: then `why` says so, and there is no file. */
export interface Made { url?: string; name?: string; size?: string; why?: string }
export type Prepared = Made[] | 'going' | 'failed';
/** After this time, the page says that something is wrong. */
export const LONGEST = 240_000;

export const sizeOf = (bytes: number) => bytes < 1e6 ? `${Math.max(1, Math.round(bytes / 1e3)).toLocaleString('en')} KB` : `${(bytes / 1e6).toFixed(bytes < 1e8 ? 1 : 0)} MB`;

/** A short file is kept in the page. A long one stays with the server, which has read all of it and says how large it is. */
async function prepare(file: Wanted, signal: AbortSignal, ask: typeof patient, keep: (file: Blob) => string): Promise<Made> {
  const response = await ask(file.long ? `${file.to}${file.to.includes('?') ? '&' : '?'}check=true` : file.to, signal);
  if (file.long && (response.status === 422 || response.status === 504)) return { why: (await response.json()).detail };
  if (!response.ok) throw new Error();
  if (file.long && response.status === 204) return { url: file.to, size: `About ${sizeOf(Number(response.headers.get('X-File-Size')))}` };
  const body = await response.blob(), name = /filename="([\w.-]+)"/.exec(response.headers.get('Content-Disposition') ?? '')?.[1];       // it says so when the data is made up
  return { url: keep(body), size: sizeOf(body.size), ...(name && { name }) };
}

/** All files or an error: when one of them fails, none is offered. `made` gets the addresses that have to be given back later. */
export async function prepareAll(files: Wanted[], signal: AbortSignal, made: string[], ask: typeof patient = patient, keep = (file: Blob) => URL.createObjectURL(file)): Promise<Made[]> {
  return Promise.all(files.map(file => prepare(file, signal, ask, body => { const url = keep(body); made.push(url); return url; })));
}
