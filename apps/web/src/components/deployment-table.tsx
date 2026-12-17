import { DeployTime } from "@/components/deploy-time"
import { Badge } from "@/components/ui/badge"
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table"
import type { DeploymentListItem } from "@/data/deployments"

const SHORT_SHA = 7

export function DeploymentTable({ deployments }: { deployments: DeploymentListItem[] }) {
    return (
        <Table>
            <TableHeader>
                <TableRow>
                    <TableHead>Deployed</TableHead>
                    <TableHead>Commit</TableHead>
                    <TableHead>Message</TableHead>
                    <TableHead>By</TableHead>
                    <TableHead className="text-right">Shipped</TableHead>
                    <TableHead>Status</TableHead>
                </TableRow>
            </TableHeader>
            <TableBody>
                {deployments.map((deployment) => (
                    <TableRow key={deployment.sha}>
                        <TableCell className="tabular-nums">
                            <DeployTime at={deployment.deployedAt} />
                        </TableCell>
                        <TableCell className="font-mono">{deployment.sha.slice(0, SHORT_SHA)}</TableCell>
                        <TableCell className="max-w-xs truncate">{deployment.message.split("\n")[0]}</TableCell>
                        <TableCell>{deployment.author}</TableCell>
                        <TableCell className="text-right tabular-nums">{deployment._count.commits}</TableCell>
                        <TableCell>
                            {deployment.incident ? (
                                <Badge variant="destructive">
                                    failed
                                    {deployment.incident.resolvedByDeploymentSha
                                        ? ` · fixed by ${deployment.incident.resolvedByDeploymentSha.slice(0, SHORT_SHA)}`
                                        : ""}
                                </Badge>
                            ) : null}
                        </TableCell>
                    </TableRow>
                ))}
            </TableBody>
        </Table>
    )
}
