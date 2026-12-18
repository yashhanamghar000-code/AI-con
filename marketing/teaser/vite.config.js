import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';

// base './' so the built page also opens from disk (file://) for frame-by-frame rendering.
export default defineConfig({ base: './', plugins: [react()] });
