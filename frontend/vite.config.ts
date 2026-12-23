/// <reference types="vitest/config" />
import tailwindcss from '@tailwindcss/vite';
import react from '@vitejs/plugin-react';
import { defineConfig } from 'vite';

export default defineConfig({
  plugins: [react(), tailwindcss()],
  server: {
    // during development the API runs on :8000 (docker compose or uvicorn)
    proxy: { '/api': 'http://127.0.0.1:8000' },
  },
  // The production build has ONE entry: index.html. Design previews (preview/*.html) are only served in dev.
  build: { rollupOptions: { input: 'index.html' } },
  test: { environment: 'jsdom', setupFiles: ['./src/test-setup.ts'], include: ['src/**/*.test.{ts,tsx}'] },
});
