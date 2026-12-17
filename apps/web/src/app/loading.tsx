import { Skeleton } from "@/components/ui/skeleton"

export default function Loading() {
    return (
        <main className="mx-auto flex w-full max-w-6xl flex-col gap-8 px-4 py-10" aria-busy="true">
            <header>
                <h1 className="text-2xl font-semibold tracking-tight">pitstop</h1>
                <p className="text-sm text-muted-foreground">Loading delivery metrics…</p>
            </header>
            <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
                {[1, 2, 3, 4].map((card) => (
                    <Skeleton key={card} className="h-32 rounded-xl" />
                ))}
            </div>
            <Skeleton className="h-64 rounded-xl" />
        </main>
    )
}
