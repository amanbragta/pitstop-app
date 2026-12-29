import { getDb } from "@/db"

export const dynamic = "force-dynamic"

type ReadyResponse = {
    status: "ready" | "unavailable"
}

export async function GET(): Promise<Response> {
    try {
        await getDb().prisma.$queryRaw`SELECT 1`
        return ready({ status: "ready" }, 200)
    } catch (error) {
        console.error(`readiness: database check failed: ${error instanceof Error ? error.message : String(error)}`)
        return ready({ status: "unavailable" }, 503)
    }
}

function ready(body: ReadyResponse, status: number): Response {
    return Response.json(body, { status, headers: { "cache-control": "no-store" } })
}
