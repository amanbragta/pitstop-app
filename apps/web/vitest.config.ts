import { defineConfig } from "vitest/config";
import tsconfigPaths from "vite-tsconfig-paths";

const testDatabaseUrl =
  process.env.TEST_DATABASE_URL ??
  "postgresql://pitstop:pitstop@127.0.0.1:5435/pitstop_test";

export default defineConfig({
  plugins: [tsconfigPaths()],
  test: {
    environment: "node",
    include: ["src/**/*.test.ts"],
    env: { DATABASE_URL: testDatabaseUrl },
    globalSetup: ["./src/test/global-setup.ts"],
    fileParallelism: false,
  },
});
