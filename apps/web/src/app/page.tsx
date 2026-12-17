import { connection } from "next/server"
import { DeploymentTable } from "@/components/deployment-table"
import { MetricCard } from "@/components/metric-card"
import { listDeployments } from "@/data/deployments"
import { getMetrics } from "@/data/metrics"
import { formatDuration, formatPercent, formatPerWeek, plural } from "@/lib/format"

export default async function DashboardPage() {
    await connection()
    const [metrics, deployments] = await Promise.all([getMetrics(), listDeployments()])
    const { deployFrequency, leadTime, changeFailureRate, recoveryTime } = metrics

    return (
        <main className="mx-auto flex w-full max-w-6xl flex-col gap-8 px-4 py-10">
            <header>
                <h1 className="text-2xl font-semibold tracking-tight">pitstop</h1>
                <p className="text-sm text-muted-foreground">
                    Delivery metrics for this project, measured from its own git history
                </p>
            </header>

            <section aria-label="DORA metrics" className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
                <MetricCard
                    title="Deploy frequency"
                    value={formatPerWeek(deployFrequency.perWeek)}
                    detail={plural(deployFrequency.deployments, "deploy")}
                />
                <MetricCard
                    title="Lead time for changes"
                    value={formatDuration(leadTime.medianSeconds)}
                    detail={`median of ${plural(leadTime.commits, "commit")} · ${leadTime.waiting} waiting`}
                />
                <MetricCard
                    title="Change failure rate"
                    value={formatPercent(changeFailureRate.rate)}
                    detail={`${plural(changeFailureRate.incidents, "incident")} in ${plural(deployFrequency.deployments, "deploy")}`}
                />
                <MetricCard
                    title="Failed deployment recovery time"
                    value={formatDuration(recoveryTime.medianSeconds)}
                    detail={`median of ${plural(recoveryTime.incidents, "fixed incident")}`}
                />
            </section>

            <section aria-labelledby="deploys-heading" className="flex flex-col gap-3">
                <h2 id="deploys-heading" className="text-lg font-medium">
                    Recent deploys
                </h2>
                {deployments.length === 0 ? (
                    <p className="text-sm text-muted-foreground">
                        No deploys yet. Run <code className="font-mono">worker backfill</code> to load the history.
                    </p>
                ) : (
                    <DeploymentTable deployments={deployments} />
                )}
            </section>
        </main>
    )
}
