import { describe, expect, it } from "vitest"
import { formatDeployTime, formatDuration, formatPercent, formatPerWeek, plural } from "@/lib/format"

describe("formatDuration", () => {
    it.each([
        [null, "—"],
        [0, "0s"],
        [59.4, "59s"],
        [232, "3m 52s"],
        [1466, "24m 26s"],
        [3 * 3600 + 5 * 60 + 9, "3h 5m"],
        [34 * 86400 + 7 * 3600, "34d 7h"],
    ])("shows %s seconds as %s", (seconds, expected) => {
        expect(formatDuration(seconds)).toBe(expected)
    })
})

describe("formatPercent", () => {
    it("rounds to a whole percent and shows nothing to measure as a dash", () => {
        expect(formatPercent(1 / 7)).toBe("14%")
        expect(formatPercent(null)).toBe("—")
    })
})

describe("formatPerWeek", () => {
    it("keeps one decimal and shows nothing to measure as a dash", () => {
        expect(formatPerWeek(0.7061)).toBe("0.7 / week")
        expect(formatPerWeek(null)).toBe("—")
    })
})

describe("formatDeployTime", () => {
    const failureTest = new Date("2026-10-21T07:21:22Z")

    it("shows the time in the zone it is given, and names the zone", () => {
        expect(formatDeployTime(failureTest, "UTC")).toBe("21 Oct 2026, 07:21 UTC")
        expect(formatDeployTime(failureTest, "Asia/Kolkata")).toBe("21 Oct 2026, 12:51 GMT+5:30")
    })
})

describe("plural", () => {
    it("adds an s for anything but one", () => {
        expect(plural(1, "deploy")).toBe("1 deploy")
        expect(plural(0, "deploy")).toBe("0 deploys")
        expect(plural(7, "deploy")).toBe("7 deploys")
    })
})
