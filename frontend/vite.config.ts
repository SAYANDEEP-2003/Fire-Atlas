import react from '@vitejs/plugin-react';
import { defineConfig } from 'vite';

const backend = 'http://127.0.0.1:8000';

export default defineConfig({
  plugins: [react()],
  server: { port: 5173, proxy: { '/api': backend, '/reference': backend } },
  build: {
    // The backend serves this folder, so the finished app needs Python only.
    outDir: '../backend/fireatlas/web',
    emptyOutDir: true,
    chunkSizeWarningLimit: 1200,
    rollupOptions: { output: { manualChunks: { maplibre: ['maplibre-gl'], echarts: ['echarts/core'] } } },
  },
});
