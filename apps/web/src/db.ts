import { PrismaPg } from "@prisma/adapter-pg"
import { Pool } from "pg"
import { getEnv } from "@/env"
import { PrismaClient } from "@/generated/prisma/client"

type Db = {
    pool: Pool
    prisma: PrismaClient
}

function createDb(): Db {
    const pool = new Pool({
        connectionString: getEnv().DATABASE_URL,
        max: 10,
        connectionTimeoutMillis: 5_000,
    })
    pool.on("error", (error) => {
        console.error(`postgres pool: idle client error: ${error.message}`)
    })
    const prisma = new PrismaClient({ adapter: new PrismaPg(pool) })
    return { pool, prisma }
}

const cache = globalThis as typeof globalThis & { pitstopDb?: Db }

export function getDb(): Db {
    cache.pitstopDb ??= createDb()
    return cache.pitstopDb
}
