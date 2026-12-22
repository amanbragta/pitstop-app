import { describe, expect, it } from "vitest"
import { getMetrics } from "@/data/metrics"
import { getDb } from "@/db"
import { setupTestDatabase } from "@/test/database"

setupTestDatabase()

const NOW = new Date("2026-11-04T08:00:00Z") // exactly 4 weeks after the baseline deploy

function deployment(sha: string, deployedAt: string) {
    return {
        sha,
        deployedAt: new Date(deployedAt),
        author: "receipt-app-ci",
        message: `deploy ${sha}`,
        webTag: `sha-${sha}`,
        workerTag: `sha-${sha}`,
    }
}

function commit(sha: string, authoredAt: string, firstDeploymentSha?: string) {
    return {
        sha,
        authoredAt: new Date(authoredAt),
        committedAt: new Date(authoredAt),
        author: "amanbragta",
        message: `commit ${sha}`,
        ...(firstDeploymentSha ? { firstDeploymentSha } : {}),
    }
}

describe("getMetrics", () => {
    it("has nothing to measure before the first deploy", async () => {
        expect(await getMetrics(NOW)).toEqual({
            deployFrequency: { perWeek: null, deployments: 0 },
            leadTime: { medianSeconds: null, commits: 0, waiting: 0 },
            changeFailureRate: { rate: null, incidents: 0 },
            recoveryTime: { medianSeconds: null, incidents: 0 },
        })
    })

    it("measures a history shaped like the real one", async () => {
        const { prisma } = getDb()
        await prisma.deployment.createMany({
            data: [
                deployment("baseline", "2026-10-07T08:00:00Z"),
                deployment("deploy-1", "2026-10-21T06:25:00Z"),
                deployment("failure", "2026-10-21T07:20:00Z"),
                deployment("revert", "2026-10-21T07:45:00Z"),
            ],
        })
        await prisma.commit.createMany({
            data: [
                commit("before-pipeline", "2026-09-10T08:00:00Z", "baseline"),
                commit("fast", "2026-10-21T06:22:00Z", "deploy-1"),
                commit("medium", "2026-10-21T06:15:00Z", "deploy-1"),
                commit("slow", "2026-10-21T05:25:00Z", "deploy-1"),
                commit("waiting", "2026-11-01T09:00:00Z"),
            ],
        })
        await prisma.incident.create({
            data: { source: "revert", failedDeploymentSha: "failure", resolvedByDeploymentSha: "revert" },
        })

        expect(await getMetrics(NOW)).toEqual({
            deployFrequency: { perWeek: 1, deployments: 4 },
            leadTime: { medianSeconds: 10 * 60, commits: 3, waiting: 1 },
            changeFailureRate: { rate: 0.25, incidents: 1 },
            recoveryTime: { medianSeconds: 25 * 60, incidents: 1 },
        })
    })

    it("takes the middle of an even number of lead times as their halfway point", async () => {
        const { prisma } = getDb()
        await prisma.deployment.createMany({
            data: [deployment("baseline", "2026-10-07T08:00:00Z"), deployment("deploy-1", "2026-10-21T07:00:00Z")],
        })
        await prisma.commit.createMany({
            data: [
                commit("two-minutes", "2026-10-21T06:58:00Z", "deploy-1"),
                commit("four-minutes", "2026-10-21T06:56:00Z", "deploy-1"),
            ],
        })

        const metrics = await getMetrics(NOW)
        expect(metrics.leadTime.medianSeconds).toBe(3 * 60)
    })

    it("measures lead time from when a commit was written, not from when a rebase re-committed it", async () => {
        const { prisma } = getDb()
        await prisma.deployment.createMany({
            data: [deployment("baseline", "2026-10-07T08:00:00Z"), deployment("deploy-1", "2026-10-21T07:00:00Z")],
        })
        await prisma.commit.create({
            data: { ...commit("rebased", "2026-10-21T06:00:00Z", "deploy-1"), committedAt: new Date("2026-10-21T06:50:00Z") },
        })

        const metrics = await getMetrics(NOW)
        expect(metrics.leadTime.medianSeconds).toBe(60 * 60)
    })

    it("counts at least one week so a brand-new history does not look absurdly frequent", async () => {
        await getDb().prisma.deployment.createMany({
            data: [deployment("d1", "2026-11-04T05:00:00Z"), deployment("d2", "2026-11-04T05:30:00Z")],
        })

        const metrics = await getMetrics(NOW)
        expect(metrics.deployFrequency.perWeek).toBe(2)
    })
})
