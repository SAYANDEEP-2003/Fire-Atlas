import react from '@vitejs/plugin-react';
import { defineConfig } from 'vite';
import vercel from '../vercel.json';

const backend = 'http://127.0.0.1:8000';

// On Vercel the pages stand alone, and ask the server that vercel.json names.
const server = new URL(vercel.redirects[0].destination).origin;

export default defineConfig(({ mode }) => ({
  plugins: [react()],
  define: { __SERVER__: JSON.stringify(mode === 'vercel' ? server : '') },
  server: { port: 5173, proxy: { '/api': backend, '/reference': backend } },
  build: {
    // The backend serves this folder, so on a computer of one's own the finished app needs Python only.
    outDir: mode === 'vercel' ? 'dist' : '../backend/fireatlas/web',
    emptyOutDir: true,
    chunkSizeWarningLimit: 1200,
    rollupOptions: { output: { manualChunks: { maplibre: ['maplibre-gl'], echarts: ['echarts/core'] } } },
  },
}));
