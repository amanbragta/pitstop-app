import { getDb } from "@/db"

const LIST_LIMIT = 50

export async function listDeployments() {
    return getDb().prisma.deployment.findMany({
        orderBy: [{ deployedAt: "desc" }, { sha: "desc" }],
        take: LIST_LIMIT,
        select: {
            sha: true,
            deployedAt: true,
            author: true,
            message: true,
            webTag: true,
            workerTag: true,
            _count: { select: { commits: true } },
            incident: {
                select: { source: true, resolvedByDeploymentSha: true },
            },
        },
    })
}

export type DeploymentListItem = Awaited<ReturnType<typeof listDeployments>>[number]
