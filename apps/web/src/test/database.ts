import { afterAll, beforeEach } from "vitest"
import { getDb } from "@/db"

export function setupTestDatabase(): void {
    beforeEach(async () => {
        await getDb().prisma.$executeRaw`TRUNCATE incidents, commits, deployments RESTART IDENTITY`
    })

    afterAll(async () => {
        await getDb().pool.end()
    })
}
