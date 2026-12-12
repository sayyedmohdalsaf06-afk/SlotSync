import { defineConfig } from "@playwright/test";
export default defineConfig({
  testDir: "./e2e",
  use: {
    actionTimeout: 5000,
    baseURL: "http://localhost:5173",
    launchOptions: { executablePath: process.env.CHROMIUM_PATH },
  },
  workers: 1,
});
