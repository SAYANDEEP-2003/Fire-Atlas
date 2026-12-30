/** How the page waits for a busy server, so that a visitor sees a slower page and no error. */

const TURNS = 5, AWAY = [1500, 4000, 9000];

/** The server has too many questions at once, from this visitor or from all of them, and says when to come back. */
export const isBusy = (response: Response) => response.status === 429 || response.status === 503 && response.headers.has('Retry-After');
/** How long it asks to wait, with a little chance in it, so that a crowd does not come back in the same moment. */
export const pauseOf = (response: Response, chance = Math.random()) => 1000 * Math.min(20, Number(response.headers.get('Retry-After')) || 2) * (1 + chance / 2);

/** Asks an address, and asks again while the server is busy or starts again after an update. */
export async function patient(address: string, signal?: AbortSignal, ask: typeof fetch = (input, init) => fetch(input, init), wait = (time: number) => new Promise<void>(done => setTimeout(done, time))): Promise<Response> {
  for (let turn = 0, away = 0; ; ) {
    let time: number;
    try {
      const response = await ask(address, { signal });
      if (!isBusy(response) || ++turn >= TURNS) return response;
      time = pauseOf(response);
    } catch (error) {
      if (!(error instanceof TypeError) || away >= AWAY.length) throw error;
      time = AWAY[away++];
    }
    await wait(time);
    signal?.throwIfAborted();
  }
}
