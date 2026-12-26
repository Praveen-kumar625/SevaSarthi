import { defineConfig } from 'vitest/config';

// Unit tests live beside the source in src/. The Playwright specs in
// e2e/ use @playwright/test and must only run via `npm run test:e2e`;
// without this include list Vitest collects them and fails the suite.
export default defineConfig({
  test: {
    include: ['src/**/*.test.{ts,tsx}'],
    exclude: ['e2e/**', 'node_modules/**', 'dist/**'],
  },
});
