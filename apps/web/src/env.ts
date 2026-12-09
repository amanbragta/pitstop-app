import { z } from "zod"

const EnvSchema = z.object({
    DATABASE_URL: z.url({ protocol: /^postgres(ql)?$/ }),
})

export type Env = z.infer<typeof EnvSchema>

export function parseEnv(source: Record<string, string | undefined>): Env {
    const result = EnvSchema.safeParse(source)
    if (!result.success) {
        throw new Error(`Invalid environment variables:\n${z.prettifyError(result.error)}`)
    }
    return result.data
}

let cached: Env | undefined

export function getEnv(): Env {
    cached ??= parseEnv(process.env)
    return cached
}
