import { afterEach, describe, expect, it, vi } from "vitest";
import { GET } from "@/app/api/health/route";

afterEach(() => {
  vi.unstubAllEnvs();
});

describe("GET /api/health", () => {
  it("responds 200 with an uncacheable JSON body", async () => {
    const response = GET();

    expect(response.status).toBe(200);
    expect(response.headers.get("content-type")).toContain("application/json");
    expect(response.headers.get("cache-control")).toBe("no-store");
    await expect(response.json()).resolves.toMatchObject({ status: "ok" });
  });

  it("reports the version supplied by the environment", async () => {
    vi.stubEnv("APP_VERSION", "sha-abc123def456");

    await expect(GET().json()).resolves.toEqual({
      status: "ok",
      version: "sha-abc123def456",
    });
  });

  it("falls back to a placeholder when the version is blank", async () => {
    vi.stubEnv("APP_VERSION", "");

    await expect(GET().json()).resolves.toEqual({
      status: "ok",
      version: "unknown",
    });
  });
});