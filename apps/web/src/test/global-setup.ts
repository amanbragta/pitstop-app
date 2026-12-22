import { execFileSync } from "node:child_process"
import { Client } from "pg"
import type { TestProject } from "vitest/node"

const TEST_DATABASE_NAME = /^[a-z0-9_]+_test$/

export default async function setup(project: TestProject): Promise<void> {
    const url = project.config.env.DATABASE_URL
    if (!url) {
        throw new Error("vitest.config.ts must set test.env.DATABASE_URL")
    }

    const databaseName = new URL(url).pathname.slice(1)
    if (!TEST_DATABASE_NAME.test(databaseName)) {
        throw new Error(`refusing to run tests against "${databaseName}": the name must end in _test`)
    }

    await createDatabaseIfMissing(url, databaseName)

    execFileSync("npx", ["prisma", "migrate", "deploy"], {
        env: { ...process.env, DATABASE_URL: url },
        stdio: "inherit",
    })
}

async function createDatabaseIfMissing(url: string, databaseName: string): Promise<void> {
    const serverUrl = new URL(url)
    serverUrl.pathname = "/postgres"

    const client = new Client({ connectionString: serverUrl.toString() })
    await client.connect()
    try {
        const existing = await client.query("SELECT 1 FROM pg_database WHERE datname = $1", [databaseName])
        if (existing.rowCount === 0) {
            await client.query(`CREATE DATABASE "${databaseName}"`)
        }
    } finally {
        await client.end()
    }
}
