import { defineConfig, devices } from "@playwright/test";
import { randomUUID } from "node:crypto";
import { resolve } from "node:path";

const python = resolve("..", "..", ".venv", "Scripts", "python.exe");
const token = "browser-fixture-token-not-a-real-credential-0000";
const databasePath = resolve("test-results", `browser-${randomUUID()}.db`);
process.env.E2E_ADMIN_TOKEN = token;

export default defineConfig({
  testDir: "./tests",
  outputDir: "./test-results/artifacts",
  fullyParallel: false,
  workers: 1,
  retries: 0,
  reporter: "list",
  use: {
    baseURL: "http://127.0.0.1:5173",
    trace: "retain-on-failure",
    ...devices["Desktop Chrome"],
  },
  webServer: [
    {
      command: `"${python}" tests\\serve_api.py`,
      url: "http://127.0.0.1:8000/health",
      env: { DEV_ADMIN_TOKEN: token, E2E_DATABASE_PATH: databasePath },
      reuseExistingServer: false,
    },
    {
      command: "npm.cmd run dev",
      url: "http://127.0.0.1:5173",
      reuseExistingServer: false,
    },
  ],
});
