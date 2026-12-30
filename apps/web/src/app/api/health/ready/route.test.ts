import { afterAll, afterEach, describe, expect, it, vi } from "vitest"
import { GET } from "@/app/api/health/ready/route"
import { getDb } from "@/db"

afterEach(() => {
    vi.restoreAllMocks()
})

afterAll(async () => {
    await getDb().pool.end()
})

describe("GET /api/health/ready", () => {
    it("responds 200 when the database answers", async () => {
        const response = await GET()

        expect(response.status).toBe(200)
        expect(response.headers.get("cache-control")).toBe("no-store")
        await expect(response.json()).resolves.toEqual({ status: "ready" })
    })

    it("responds 503 without the error details when the database does not answer", async () => {
        const failure = new Error("connect ECONNREFUSED 10.0.12.7:5432")
        vi.spyOn(getDb().prisma, "$queryRaw").mockRejectedValue(failure)
        const log = vi.spyOn(console, "error").mockImplementation(() => {})

        const response = await GET()

        expect(response.status).toBe(503)
        expect(response.headers.get("cache-control")).toBe("no-store")
        await expect(response.json()).resolves.toEqual({ status: "unavailable" })
        expect(log).toHaveBeenCalledWith(expect.stringContaining("ECONNREFUSED"))
    })
})
