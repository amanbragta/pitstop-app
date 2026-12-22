"use client"

import { useEffect } from "react"
import { Button } from "@/components/ui/button"

export default function DashboardError({ error, retry }: { error: unknown; retry: () => void }) {
    useEffect(() => {
        console.error(error)
    }, [error])

    const digest = error instanceof Error && "digest" in error ? String(error.digest) : null

    return (
        <main className="mx-auto flex w-full max-w-6xl flex-col items-start gap-4 px-4 py-10">
            <h1 className="text-2xl font-semibold tracking-tight">pitstop</h1>
            <p className="text-sm">The delivery metrics could not be loaded.</p>
            {digest ? <p className="font-mono text-xs text-muted-foreground">Error reference: {digest}</p> : null}
            <Button onClick={() => retry()}>Try again</Button>
        </main>
    )
}
