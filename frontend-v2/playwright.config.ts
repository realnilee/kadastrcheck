import { defineConfig } from "@playwright/test";

/**
 * Сквозные проверки интерфейса: npm run test:e2e
 * Использует установленный Google Chrome (отдельно скачивать браузер не нужно).
 * Если сервер уже запущен на BASE_URL, он используется; иначе запускается npm run dev.
 * Проверки живого режима (LIVE_API=1) запускаются на сервере, поднятом с ENABLE_MOCK_API=1,
 * см. frontend-v2/README.md.
 */
const baseURL = process.env.BASE_URL ?? "http://localhost:3000";

export default defineConfig({
  testDir: "./tests/e2e",
  timeout: 45_000,
  retries: 0,
  workers: 1,
  reporter: [["list"]],
  use: { baseURL, channel: "chrome", viewport: { width: 1440, height: 900 }, locale: "ru-RU" },
  webServer: { command: "npm run dev", url: baseURL, reuseExistingServer: true, timeout: 120_000 },
});
