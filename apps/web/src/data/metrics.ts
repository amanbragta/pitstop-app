import { z } from "zod"
import { getDb } from "@/db"

const DAY_MS = 24 * 60 * 60 * 1000

const MetricsRow = z.object({
    deployments: z.number().int(),
    firstDeployedAt: z.date().nullable(),
    incidents: z.number().int(),
    shippedCommits: z.number().int(),
    waitingCommits: z.number().int(),
    medianLeadTimeSeconds: z.number().nullable(),
    recoveries: z.number().int(),
    medianRecoverySeconds: z.number().nullable(),
})

export async function getMetrics(now: Date = new Date()) {
    const rows = await getDb().prisma.$queryRaw`
        WITH baseline AS (
            SELECT sha FROM deployments ORDER BY deployed_at, sha LIMIT 1
        ),
        lead_times AS (
            SELECT EXTRACT(EPOCH FROM d.deployed_at - c.committed_at) AS seconds
            FROM commits c
            JOIN deployments d ON d.sha = c.first_deployment_sha
            WHERE d.sha <> (SELECT sha FROM baseline)
        ),
        recoveries AS (
            SELECT EXTRACT(EPOCH FROM fixed.deployed_at - failed.deployed_at) AS seconds
            FROM incidents i
            JOIN deployments failed ON failed.sha = i.failed_deployment_sha
            JOIN deployments fixed ON fixed.sha = i.resolved_by_deployment_sha
        )
        SELECT
            (SELECT count(*) FROM deployments)::int AS "deployments",
            (SELECT min(deployed_at) FROM deployments) AS "firstDeployedAt",
            (SELECT count(*) FROM incidents)::int AS "incidents",
            (SELECT count(*) FROM lead_times)::int AS "shippedCommits",
            (SELECT count(*) FROM commits WHERE first_deployment_sha IS NULL)::int AS "waitingCommits",
            (SELECT percentile_cont(0.5) WITHIN GROUP (ORDER BY seconds) FROM lead_times)::float8
                AS "medianLeadTimeSeconds",
            (SELECT count(*) FROM recoveries)::int AS "recoveries",
            (SELECT percentile_cont(0.5) WITHIN GROUP (ORDER BY seconds) FROM recoveries)::float8
                AS "medianRecoverySeconds"
    `
    const [row] = z.tuple([MetricsRow]).parse(rows)

    const weeks = row.firstDeployedAt
        ? Math.max((now.getTime() - row.firstDeployedAt.getTime()) / (7 * DAY_MS), 1)
        : null

    return {
        deployFrequency: {
            perWeek: weeks === null ? null : row.deployments / weeks,
            deployments: row.deployments,
        },
        leadTime: {
            medianSeconds: row.medianLeadTimeSeconds,
            commits: row.shippedCommits,
            waiting: row.waitingCommits,
        },
        changeFailureRate: {
            rate: row.deployments === 0 ? null : row.incidents / row.deployments,
            incidents: row.incidents,
        },
        recoveryTime: {
            medianSeconds: row.medianRecoverySeconds,
            incidents: row.recoveries,
        },
    }
}

export type Metrics = Awaited<ReturnType<typeof getMetrics>>
