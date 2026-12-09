import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';
import { fileURLToPath, URL } from 'node:url';

// FastAPI neev_backend target for the dev proxy. Change if your backend runs elsewhere.
const target = 'http://localhost:8000';

export default defineConfig({
  base: process.env.VITE_SINGLE ? './' : '/',
  plugins: [react()],
  // Only scan the app entry for dependencies; share/*.html are standalone exports with their own bundles.
  optimizeDeps: { entries: ['index.html'] },
  resolve: { alias: { '@': fileURLToPath(new URL('./src', import.meta.url)) } },
  server: {
    port: 5173,
    proxy: { '/api': { target, changeOrigin: true } },
  },
});
