declare const __SERVER__: string | undefined;
/** Where the data comes from. Empty when the pages and the data have the same address, and the Azure server when the pages are on Vercel. */
export const SERVER: string = typeof __SERVER__ === 'string' ? __SERVER__ : '';
