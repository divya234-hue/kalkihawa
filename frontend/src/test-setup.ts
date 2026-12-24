import '@testing-library/jest-dom/vitest';

// jsdom has no ResizeObserver; the chart library needs one. It never fires here, which is fine for these tests.
class NoResize { observe() {} unobserve() {} disconnect() {} }
globalThis.ResizeObserver ??= NoResize as unknown as typeof ResizeObserver;

// remove what each test rendered (automatic only when vitest globals are on, which they are not here)
import { cleanup } from '@testing-library/react';
import { afterEach } from 'vitest';
afterEach(cleanup);
