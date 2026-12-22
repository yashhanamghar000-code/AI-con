import { defineConfig, loadEnv, type Plugin } from 'vite';
import react from '@vitejs/plugin-react';
import { fileURLToPath, URL } from 'node:url';

// FastAPI admiro_backend target for the dev proxy. Change if your backend runs elsewhere.
const target = 'http://localhost:8000';

/** Adds the Google Search Console / Bing Webmaster verification tags, only when their values are set. */
function siteVerification(env: Record<string, string>): Plugin {
  const tags: { name: string; content: string }[] = [];
  const clean = (v?: string) => (v || '').trim().replace(/[^A-Za-z0-9_\-]/g, '');
  if (clean(env.VITE_GOOGLE_SITE_VERIFICATION)) tags.push({ name: 'google-site-verification', content: clean(env.VITE_GOOGLE_SITE_VERIFICATION) });
  if (clean(env.VITE_BING_SITE_VERIFICATION)) tags.push({ name: 'msvalidate.01', content: clean(env.VITE_BING_SITE_VERIFICATION) });
  return {
    name: 'admiro-site-verification',
    transformIndexHtml: () => tags.map((t) => ({ tag: 'meta', attrs: t, injectTo: 'head' as const })),
  };
}

export default defineConfig(({ mode }) => ({
  base: process.env.VITE_SINGLE ? './' : '/',
  plugins: [react(), siteVerification(loadEnv(mode, process.cwd(), 'VITE_'))],
  // Only scan the app entry for dependencies.
  optimizeDeps: { entries: ['index.html'] },
  resolve: { alias: { '@': fileURLToPath(new URL('./src', import.meta.url)) } },
  server: {
    port: 5173,
    proxy: { '/api': { target, changeOrigin: true } },
  },
}));
