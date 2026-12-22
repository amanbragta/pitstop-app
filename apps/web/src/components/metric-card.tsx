import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card"

type MetricCardProps = {
    title: string
    value: string
    detail: string
}

export function MetricCard({ title, value, detail }: MetricCardProps) {
    return (
        <Card>
            <CardHeader>
                <CardDescription>{title}</CardDescription>
                <CardTitle className="text-3xl font-semibold tabular-nums">{value}</CardTitle>
            </CardHeader>
            <CardContent className="text-xs text-muted-foreground">{detail}</CardContent>
        </Card>
    )
}
