import { describe, expect, it } from "vitest"
import { listDeployments } from "@/data/deployments"
import { getDb } from "@/db"
import { setupTestDatabase } from "@/test/database"

setupTestDatabase()

function deployment(sha: string, deployedAt: string) {
    return {
        sha,
        deployedAt: new Date(deployedAt),
        author: "receipt-app-ci",
        message: `deploy: receipt-app ${sha}`,
        webTag: `sha-${sha}`,
        workerTag: `sha-${sha}`,
    }
}

describe("listDeployments", () => {
    it("returns an empty list when nothing has been deployed", async () => {
        expect(await listDeployments()).toEqual([])
    })

    it("lists the failure test, its revert and a normal deploy like the real history", async () => {
        const { prisma } = getDb()
        await prisma.deployment.createMany({
            data: [
                deployment("deploy-ok", "2026-10-21T06:25:48Z"),
                { ...deployment("failure-test", "2026-10-21T07:16:13Z"), author: "amanbragta", webTag: "sha-000000000000" },
                { ...deployment("revert", "2026-10-21T07:45:48Z"), author: "amanbragta" },
            ],
        })
        await prisma.commit.createMany({
            data: [
                { sha: "commit-1", committedAt: new Date("2026-10-21T06:20:00Z"), authoredAt: new Date("2026-10-21T06:20:00Z"), author: "amanbragta", message: "one", firstDeploymentSha: "deploy-ok" },
                { sha: "commit-2", committedAt: new Date("2026-10-21T06:21:00Z"), authoredAt: new Date("2026-10-21T06:21:00Z"), author: "amanbragta", message: "two", firstDeploymentSha: "deploy-ok" },
                { sha: "commit-3", committedAt: new Date("2026-10-21T08:00:00Z"), authoredAt: new Date("2026-10-21T08:00:00Z"), author: "amanbragta", message: "not shipped yet" },
            ],
        })
        await prisma.incident.create({
            data: { source: "revert", failedDeploymentSha: "failure-test", resolvedByDeploymentSha: "revert" },
        })

        const list = await listDeployments()

        expect(list.map((d) => d.sha)).toEqual(["revert", "failure-test", "deploy-ok"])
        expect(list.map((d) => d._count.commits)).toEqual([0, 0, 2])
        expect(list.map((d) => d.incident)).toEqual([
            null,
            { source: "revert", resolvedByDeploymentSha: "revert" },
            null,
        ])
    })

    it("breaks a tie on deploy time by sha, so the order never changes between runs", async () => {
        await getDb().prisma.deployment.createMany({
            data: [deployment("aaa", "2026-11-13T15:29:17Z"), deployment("bbb", "2026-11-13T15:29:17Z")],
        })

        const list = await listDeployments()

        expect(list.map((d) => d.sha)).toEqual(["bbb", "aaa"])
    })

    it("returns at most 50 deploys, the newest ones", async () => {
        const start = Date.parse("2026-01-01T00:00:00Z")
        await getDb().prisma.deployment.createMany({
            data: Array.from({ length: 51 }, (_, i) =>
                deployment(`deploy-${String(i).padStart(2, "0")}`, new Date(start + i * 60_000).toISOString()),
            ),
        })

        const list = await listDeployments()

        expect(list).toHaveLength(50)
        expect(list[0]?.sha).toBe("deploy-50")
        expect(list.at(-1)?.sha).toBe("deploy-01")
    })
})
