import { describe, expect, it } from "vitest"
import { parseEnv } from "@/env"

const LOCAL_URL = "postgresql://pitstop:pitstop@localhost:5435/pitstop"

function errorMessageFor(source: Record<string, string | undefined>): string {
    try {
        parseEnv(source)
    } catch (error) {
        if (error instanceof Error) return error.message
        throw error
    }
    throw new Error("expected parseEnv to throw, but it returned")
}

describe("parseEnv", () => {
    it.each([
        LOCAL_URL,
        "postgres://pitstop:pitstop@localhost:5435/pitstop",
    ])("accepts %s", (url) => {
        expect(parseEnv({ DATABASE_URL: url })).toEqual({ DATABASE_URL: url })
    })

    it("drops variables it does not know", () => {
        const env = parseEnv({ DATABASE_URL: LOCAL_URL, PATH: "/usr/bin", HOME: "/home/dev" })

        expect(env).toEqual({ DATABASE_URL: LOCAL_URL })
    })

    it.each([
        { problem: "missing", value: undefined },
        { problem: "empty", value: "" },
        { problem: "not a URL", value: "not a url" },
        { problem: "not a Postgres URL", value: "https://db.example.com/pitstop" },
    ])("rejects a DATABASE_URL that is $problem", ({ value }) => {
        expect(errorMessageFor({ DATABASE_URL: value })).toContain("DATABASE_URL")
    })

    it("never puts the value into the error message", () => {
        const message = errorMessageFor({ DATABASE_URL: "https://pitstop:s3cret-password@db.example.com/pitstop" })

        expect(message).toContain("DATABASE_URL")
        expect(message).not.toContain("s3cret-password")
    })
})
