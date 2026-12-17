"use client"

import { useSyncExternalStore } from "react"
import { formatDeployTime } from "@/lib/format"

const nothingToWatch = () => () => {}

export function DeployTime({ at }: { at: Date }) {
    const inBrowser = useSyncExternalStore(
        nothingToWatch,
        () => true,
        () => false,
    )
    const utc = formatDeployTime(at, "UTC")

    return (
        <time dateTime={at.toISOString()} title={utc}>
            {inBrowser ? formatDeployTime(at) : utc}
        </time>
    )
}
