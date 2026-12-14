import 'dotenv/config'
import { z } from 'zod'

const envSchema = z.object({
  NODE_ENV: z.enum(['development', 'test', 'production']).default('development'),
  // .env values arrive as strings, so coerce converts "4000" -> 4000
  PORT: z.coerce.number().int().positive().default(4000),
  CORS_ORIGIN: z.url(),
  DATABASE_URL: z.string().min(1, 'DATABASE_URL is required'),
})

const parsed = envSchema.safeParse(process.env)

if (!parsed.success) {
  console.error(
    'Invalid environment variables:',
    z.flattenError(parsed.error).fieldErrors,
  )
  // Stop immediately on boot instead of failing later during a user request
  process.exit(1)
}

export const env = parsed.data
