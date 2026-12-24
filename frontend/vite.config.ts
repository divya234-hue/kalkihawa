/// <reference types="vitest/config" />
import tailwindcss from '@tailwindcss/vite';
import react from '@vitejs/plugin-react';
import { defineConfig } from 'vite';

// During development (and `vite preview`) /api is forwarded to the local API: docker compose runs it on :8000.
// KALKIHAWA_API_PROXY points it elsewhere, e.g. for the screenshot script.
const apiTarget = process.env.KALKIHAWA_API_PROXY ?? 'http://127.0.0.1:8000';

export default defineConfig({
  plugins: [react(), tailwindcss()],
  server: { proxy: { '/api': apiTarget } },
  preview: { proxy: { '/api': apiTarget } },
  // The production build has ONE entry: index.html. Design previews (preview/*.html) are only served in dev.
  build: { rollupOptions: { input: 'index.html' } },
  test: { environment: 'jsdom', setupFiles: ['./src/test-setup.ts'], include: ['src/**/*.test.{ts,tsx}'] },
});
