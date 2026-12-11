import { defineConfig } from "@playwright/test";

const port = 5182;
const baseURL = `http://127.0.0.1:${port}`;
const liveSecurity = process.env.DAILY_BREW_E2E_HTTPS === "1";

export default defineConfig({
  testDir: "./e2e",
  fullyParallel: true,
  workers: 2,
  retries: 0,
  use: { baseURL },
  projects: liveSecurity
    ? [
        {
          name: "local-https",
          testMatch: "**/security.spec.ts",
          use: {
            browserName: "chromium",
            baseURL: "https://127.0.0.1:8447",
            ignoreHTTPSErrors: true,
          },
        },
      ]
    : [390, 768, 1440].map((width) => ({
        name: `chromium-${width}`,
        testIgnore: "**/security.spec.ts",
        use: { browserName: "chromium", viewport: { width, height: 900 } },
      })),
  webServer: liveSecurity
    ? undefined
    : {
        command: `npm run build && npm exec -- vite preview --host 127.0.0.1 --port ${port} --strictPort`,
        url: baseURL,
        reuseExistingServer: false,
        timeout: 120000,
      },
});
