
export const dynamic = "force-dynamic"

type HealthResponse = {
    status: 'ok',
    version: string
}

export function GET(): Response {
    const body: HealthResponse = {
        status: 'ok',
        version: process.env.APP_VERSION || "unknown",
    }

    return Response.json(body, {headers: { "cache-control": "no-store" }})
}