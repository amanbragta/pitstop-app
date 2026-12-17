const MINUTE = 60
const HOUR = 60 * MINUTE
const DAY = 24 * HOUR

const DEPLOY_TIME: Intl.DateTimeFormatOptions = {
    day: "numeric",
    month: "short",
    year: "numeric",
    hour: "2-digit",
    minute: "2-digit",
    hourCycle: "h23",
    timeZoneName: "short",
}

export function formatDuration(seconds: number | null): string {
    if (seconds === null) return "—"
    const total = Math.round(seconds)
    if (total < MINUTE) return `${total}s`
    if (total < HOUR) return `${Math.floor(total / MINUTE)}m ${total % MINUTE}s`
    if (total < DAY) return `${Math.floor(total / HOUR)}h ${Math.floor((total % HOUR) / MINUTE)}m`
    return `${Math.floor(total / DAY)}d ${Math.floor((total % DAY) / HOUR)}h`
}

export function formatPercent(rate: number | null): string {
    return rate === null ? "—" : `${Math.round(rate * 100)}%`
}

export function formatPerWeek(perWeek: number | null): string {
    return perWeek === null ? "—" : `${perWeek.toFixed(1)} / week`
}

export function formatDeployTime(date: Date, timeZone?: string): string {
    return new Intl.DateTimeFormat("en-GB", { ...DEPLOY_TIME, timeZone }).format(date)
}

export function plural(count: number, noun: string): string {
    return `${count} ${noun}${count === 1 ? "" : "s"}`
}
