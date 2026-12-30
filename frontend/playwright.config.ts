import { defineConfig } from "@playwright/test"

export default defineConfig({
  testDir: "tests",
  workers: 1,
  timeout: 60000,
  expect: { timeout: 10000 },
  reporter: "list",
  use: {
    actionTimeout: 8000,
    baseURL: "http://127.0.0.1:3199",
    locale: "zh-CN",
    channel: process.env.PW_CHANNEL,
    launchOptions: { args: ["--enable-unsafe-swiftshader"] },
    screenshot: "only-on-failure",
    trace: "retain-on-failure",
  },
  projects: [
    { name: "desktop", use: { viewport: { width: 1366, height: 900 } } },
    { name: "mobile", use: { viewport: { width: 390, height: 844 }, isMobile: true, hasTouch: true } },
  ],
  webServer: [
    {
      command: "python tests/serve_browser.py",
      cwd: "../backend",
      url: "http://127.0.0.1:8199/health",
      reuseExistingServer: false,
      timeout: 45000,
    },
    {
      command: "node node_modules/nuxt/bin/nuxt.mjs dev --host 127.0.0.1 --port 3199",
      url: "http://127.0.0.1:3199",
      timeout: 90000,
      reuseExistingServer: false,
      env: { NUXT_TELEMETRY_DISABLED: "1", NUXT_API_PROXY: "http://127.0.0.1:8199/api/**" },
    },
  ],
})
