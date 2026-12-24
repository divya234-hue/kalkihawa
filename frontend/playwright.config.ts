// End-to-end test: the real page in Microsoft Edge (installed on Windows), served by the Vite dev server.
// On your PC it uses the installed Edge; in GitHub Actions (CI=true) Playwright's own Chromium.
// The API is NOT needed: the test answers /api/v1 requests with real responses saved in src/test/fixtures/.
import { defineConfig } from '@playwright/test';

export default defineConfig({
  testDir: 'e2e',
  timeout: 30_000,
  use: { channel: process.env.CI ? undefined : 'msedge', baseURL: 'http://localhost:4190', reducedMotion: 'reduce' },
  webServer: { command: 'npx vite --port 4190 --strictPort --bypass-lock', url: 'http://localhost:4190', reuseExistingServer: false },
});
