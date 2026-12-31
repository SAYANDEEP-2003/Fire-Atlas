import { useState } from 'react';

const kept = new Map<string, unknown>();

/** Like useState, but the choice is still there when the reader comes back from another page. With another key it begins anew. */
export function useKept<T>(key: string, first: T | (() => T)): [T, (next: T) => void] {
  const [value, setValue] = useState<T>(() => kept.has(key) ? kept.get(key) as T : first instanceof Function ? first() : first);
  return [value, next => { kept.set(key, next); setValue(() => next); }];
}
