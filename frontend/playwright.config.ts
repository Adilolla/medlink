import { defineConfig } from "@playwright/test";
export default defineConfig({
  testDir: "./e2e",
  timeout: 120_000,
  workers: 1,
  reporter: "list",
  use: {
    baseURL: "http://127.0.0.1:5137",
    viewport: { width: 1440, height: 900 },
    timezoneId: "UTC",
  },
  webServer: [
    {
      command: "python3 ../scripts/e2e_server.py",
      url: "http://127.0.0.1:8137/api/health",
      reuseExistingServer: false,
    },
    {
      command: "npm run dev -- --port 5137 --strictPort",
      env: { MEDLINK_PROXY: "http://127.0.0.1:8137" },
      url: "http://127.0.0.1:5137",
      reuseExistingServer: false,
    },
  ],
});
