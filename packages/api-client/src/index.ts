import { z } from 'zod';

/** Paths the client calls. Checked against the API's OpenAPI document in contract.test.ts. */
export const endpoints = {
  health: { method: 'get', path: '/health' },
} as const;

export const healthSchema = z.object({
  status: z.literal('ok'),
  service: z.string(),
  version: z.string(),
});
export type Health = z.infer<typeof healthSchema>;

export class ApiError extends Error {
  readonly status: number;

  constructor(status: number, message: string) {
    super(message);
    this.name = 'ApiError';
    this.status = status;
  }
}

export interface ApiClientOptions {
  baseUrl: string;
  /** Injectable for tests; defaults to the platform's global fetch (React Native, browsers, Node). */
  fetch?: typeof fetch;
  timeoutMs?: number;
}

export function createApiClient({ baseUrl, fetch: fetchImpl = fetch, timeoutMs = 10_000 }: ApiClientOptions) {
  const root = baseUrl.replace(/\/+$/, '');

  async function get<T>(path: string, schema: z.ZodType<T>): Promise<T> {
    const response = await fetchImpl(`${root}${path}`, {
      headers: { Accept: 'application/json' },
      signal: AbortSignal.timeout(timeoutMs),
    });
    if (!response.ok) throw new ApiError(response.status, `GET ${path} failed with ${response.status}`);
    return schema.parse(await response.json());
  }

  return {
    getHealth: () => get(endpoints.health.path, healthSchema),
  };
}

export type ApiClient = ReturnType<typeof createApiClient>;
