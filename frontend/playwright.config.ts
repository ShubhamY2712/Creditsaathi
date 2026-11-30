import { defineConfig } from "@playwright/test";

// Run with the backend (port 8000) and `npm run build && npm start` (port 3000) already up.
export default defineConfig({
  testDir: "tests",
  use: {
    baseURL: process.env.BASE_URL ?? "http://localhost:3000",
    viewport: { width: 1366, height: 768 },
    launchOptions: process.env.CHROME_PATH ? { executablePath: process.env.CHROME_PATH } : {},
  },
});
