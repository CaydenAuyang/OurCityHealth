import { defineConfig, devices } from '@playwright/test';

// The same checks as playwright.config.ts, run in the other two browser engines: Firefox (Gecko)
// and WebKit, the engine behind Safari on a Mac and every browser on an iPhone. The projects keep
// the names `desktop` and `phone` because some checks choose themselves by those names.
//
//   npx playwright install firefox webkit
//   OCH_ENGINE=webkit npx playwright test -c playwright.engines.config.ts
//   OCH_ENGINE=firefox npx playwright test -c playwright.engines.config.ts
//
// Firefox has no phone project: Playwright cannot give it a phone's touch screen and viewport.
// Headless Firefox on a machine with no graphics card has no WebGL, so the front door shows its
// still picture there and the checks that need the live globe fail; OCH_HEADED=1 under xvfb-run
// with software GL (Mesa) gives it one. That mode runs one test at a time: two Firefox windows on
// one virtual display with no window manager get in each other's way, and with two workers each
// full run failed one to three checks that pass by themselves (the audit of 2026-12-09).
const engine = process.env.OCH_ENGINE ?? 'webkit';
const headed = process.env.OCH_HEADED === '1';

export default defineConfig({
  testDir: './tests',
  fullyParallel: true,
  workers: headed ? 1 : undefined,
  forbidOnly: !!process.env.CI,
  reporter: process.env.CI ? 'github' : 'list',
  use: { baseURL: 'http://127.0.0.1:4321', trace: 'off' },
  webServer: {
    command: 'node tests/serve.mjs',
    url: 'http://127.0.0.1:4321/',
    reuseExistingServer: !process.env.CI,
  },
  projects:
    engine === 'firefox'
      ? [
          {
            name: 'desktop',
            use: {
              ...devices['Desktop Firefox'],
              headless: !headed,
              launchOptions: headed ? { firefoxUserPrefs: { 'webgl.force-enabled': true } } : {},
            },
          },
        ]
      : [
          { name: 'desktop', use: { ...devices['Desktop Safari'] } },
          { name: 'phone', use: { ...devices['iPhone 14'] } },
        ],
});
