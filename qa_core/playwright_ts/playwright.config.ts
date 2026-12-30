import { defineConfig } from '@playwright/test';
import { resolve } from 'node:path';

const video = process.env.VIDEO_MODE === 'on' ? 'on' :
  process.env.VIDEO_MODE === 'retain-on-failure' ? 'retain-on-failure' : 'off';
const trace = process.env.TRACE_MODE === 'off' ? 'off' :
  process.env.TRACE_MODE === 'on' ? 'on' : 'retain-on-failure';

export default defineConfig({
  testDir: './specs',
  workers: 1,
  retries: 0,
  timeout: 90_000,
  outputDir: process.env.QA_PW_OUTPUT || resolve(__dirname, 'test-results'),
  reporter: [['list'], ['./fixtures/reporter'], ['html', { open: 'never' }]],
  use: {
    headless: process.env.HEADLESS !== '0',
    channel: process.env.BROWSER_CHANNEL || undefined,
    actionTimeout: 10_000,
    launchOptions: { slowMo: Number(process.env.QA_SLOW_MO || 0) },
    trace,
    video,
  },
});
