import { defineConfig } from "@playwright/test";
const production = process.env.MEDLINK_E2E_PRODUCTION === "1";
export default defineConfig({
  testDir: "./e2e",
  timeout: 120_000,
  workers: 1,
  reporter: "list",
  use: {
    baseURL: production ? "http://127.0.0.1:8137" : "http://127.0.0.1:5137",
    viewport: { width: 1440, height: 900 },
    timezoneId: "UTC",
  },
  webServer: [
    {
      command: "python3 ../scripts/e2e_server.py",
      url: "http://127.0.0.1:8137/api/health",
      reuseExistingServer: false,
    },
    ...(!production ? [{
      command: "npm run dev -- --port 5137 --strictPort",
      env: { MEDLINK_PROXY: "http://127.0.0.1:8137" },
      url: "http://127.0.0.1:5137",
      reuseExistingServer: false,
    }] : []),
  ],
});
