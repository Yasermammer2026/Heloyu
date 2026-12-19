import { z } from 'zod';

// --- Schemas (checked against the API's OpenAPI document in contract.test.ts) -----------------------------
export const healthSchema = z.object({
  status: z.literal('ok'),
  service: z.string(),
  version: z.string(),
});
export type Health = z.infer<typeof healthSchema>;

export const languageSchema = z.enum(['en', 'ar']);
export type AppLanguage = z.infer<typeof languageSchema>;

export const accountStatusSchema = z.enum([
  'pending_eligibility',
  'onboarding',
  'active',
  'restricted',
  'deletion_pending',
]);
export type AccountStatus = z.infer<typeof accountStatusSchema>;

export const accountSchema = z.object({
  id: z.string(),
  email: z.string().nullable(),
  status: accountStatusSchema,
  language: languageSchema,
  created_at: z.string(),
});
export type Account = z.infer<typeof accountSchema>;

export const sessionSchema = z.object({
  access_token: z.string(),
  refresh_token: z.string(),
  token_type: z.literal('bearer'),
  expires_in: z.number(),
  account: accountSchema,
});
export type Session = z.infer<typeof sessionSchema>;

export const acceptedSchema = z.object({ status: z.literal('accepted') });

export const oauthStartSchema = z.object({ authorize_url: z.string() });

export const authOptionsSchema = z.object({
  providers: z.array(z.string()),
  minimum_age: z.number(),
  password_min_length: z.number(),
});
export type AuthOptions = z.infer<typeof authOptionsSchema>;

export const legalKindSchema = z.enum(['terms', 'privacy', 'community_rules']);
export type LegalKind = z.infer<typeof legalKindSchema>;
export const legalDocumentSchema = z.object({
  kind: legalKindSchema,
  version: z.string(),
  locale: languageSchema,
  title: z.string(),
  body: z.string(),
  is_draft: z.boolean(),
});
export type LegalDocument = z.infer<typeof legalDocumentSchema>;

export const errorSchema = z.object({
  error: z.object({
    code: z.string(),
    message: z.string(),
    fields: z.record(z.string(), z.array(z.string())).optional(),
    request_id: z.string(),
  }),
});

// --- Request bodies ---------------------------------------------------------------------------------------
export interface RegisterBody {
  email: string;
  password: string;
  date_of_birth: string; // YYYY-MM-DD
  terms_version: string;
  privacy_version: string;
  accept_terms: true;
  language: AppLanguage;
  device_binding: string;
}
export interface VerifyBody {
  email: string;
  code: string;
  device_binding: string;
}
export interface SignInBody {
  email: string;
  password: string;
}
export interface ForgotPasswordBody {
  email: string;
  device_binding: string;
  language: AppLanguage;
}
export interface ResetPasswordBody {
  email: string;
  code: string;
  new_password: string;
  device_binding: string;
}
export interface OAuthExchangeBody {
  auth_code: string;
  code_verifier: string;
  language: AppLanguage;
}
export interface EligibilityBody {
  date_of_birth: string;
  terms_version: string;
  privacy_version: string;
}

/** Every path the client calls, with its success status and response schema. Checked in contract.test.ts. */
export const endpoints = {
  health: { method: 'get', path: '/health', status: 200, response: healthSchema },
  authOptions: { method: 'get', path: '/v1/auth/options', status: 200, response: authOptionsSchema },
  register: { method: 'post', path: '/v1/auth/register', status: 202, response: acceptedSchema },
  verify: { method: 'post', path: '/v1/auth/verify', status: 200, response: sessionSchema },
  signIn: { method: 'post', path: '/v1/auth/sign-in', status: 200, response: sessionSchema },
  refresh: { method: 'post', path: '/v1/auth/refresh', status: 200, response: sessionSchema },
  signOut: { method: 'post', path: '/v1/auth/sign-out', status: 204, response: null },
  forgotPassword: { method: 'post', path: '/v1/auth/password/forgot', status: 202, response: acceptedSchema },
  resetPassword: { method: 'post', path: '/v1/auth/password/reset', status: 200, response: sessionSchema },
  oauthAuthorize: {
    method: 'get',
    path: '/v1/auth/oauth/{provider}/authorize',
    status: 200,
    response: oauthStartSchema,
  },
  oauthExchange: { method: 'post', path: '/v1/auth/oauth/exchange', status: 200, response: sessionSchema },
  me: { method: 'get', path: '/v1/me', status: 200, response: accountSchema },
  updateMe: { method: 'patch', path: '/v1/me', status: 200, response: accountSchema },
  confirmEligibility: { method: 'post', path: '/v1/me/eligibility', status: 200, response: accountSchema },
  legal: { method: 'get', path: '/v1/legal/{kind}', status: 200, response: legalDocumentSchema },
} as const;

// --- Errors -----------------------------------------------------------------------------------------------
export class ApiError extends Error {
  readonly status: number;
  /** The API's machine code (e.g. invalid_credentials); `network_error` / `timeout` / `bad_response` locally. */
  readonly code: string;
  readonly fields: Record<string, string[]>;
  readonly requestId: string | undefined;
  readonly retryAfterSeconds: number | undefined;

  constructor(
    status: number,
    code: string,
    message: string,
    extra: {
      fields?: Record<string, string[]> | undefined;
      requestId?: string | undefined;
      retryAfterSeconds?: number | undefined;
    } = {},
  ) {
    super(message);
    this.name = 'ApiError';
    this.status = status;
    this.code = code;
    this.fields = extra.fields ?? {};
    this.requestId = extra.requestId;
    this.retryAfterSeconds = extra.retryAfterSeconds;
  }
}

// --- Client -----------------------------------------------------------------------------------------------
export interface TokenSource {
  /** The current access token, or null when signed out. */
  accessToken(): Promise<string | null>;
  /** Refresh the session after an expired token; returns the new access token, or null if signed out. */
  refresh(): Promise<string | null>;
}

export interface ApiClientOptions {
  baseUrl: string;
  /** Injectable for tests; defaults to the platform's global fetch (React Native, browsers, Node). */
  fetch?: typeof fetch;
  timeoutMs?: number;
  /** Supplies tokens for authenticated calls; one automatic refresh-and-retry on an expired token. */
  tokens?: TokenSource;
}

type Method = 'get' | 'post' | 'patch' | 'delete';

interface CallOptions {
  body?: unknown;
  query?: Record<string, string>;
  auth?: boolean;
}

export function createApiClient({
  baseUrl,
  fetch: fetchImpl = fetch,
  timeoutMs = 10_000,
  tokens,
}: ApiClientOptions) {
  const root = baseUrl.replace(/\/+$/, '');

  async function send(method: Method, path: string, options: CallOptions, token: string | null) {
    const headers: Record<string, string> = { Accept: 'application/json' };
    if (options.body !== undefined) headers['Content-Type'] = 'application/json';
    if (token) headers.Authorization = `Bearer ${token}`;
    const query = options.query ? `?${new URLSearchParams(options.query).toString()}` : '';
    try {
      return await fetchImpl(`${root}${path}${query}`, {
        method: method.toUpperCase(),
        headers,
        body: options.body === undefined ? null : JSON.stringify(options.body),
        signal: AbortSignal.timeout(timeoutMs),
      });
    } catch (error) {
      const timedOut =
        error instanceof Error && (error.name === 'TimeoutError' || error.name === 'AbortError');
      throw new ApiError(0, timedOut ? 'timeout' : 'network_error', `${method.toUpperCase()} ${path} failed`);
    }
  }

  async function toError(response: Response, method: Method, path: string): Promise<ApiError> {
    const retry = Number(response.headers.get('Retry-After'));
    const extra = { retryAfterSeconds: Number.isFinite(retry) && retry > 0 ? retry : undefined };
    try {
      const parsed = errorSchema.safeParse(await response.json());
      if (parsed.success) {
        const { code, message, fields, request_id } = parsed.data.error;
        return new ApiError(response.status, code, message, { ...extra, fields, requestId: request_id });
      }
    } catch {
      // not JSON: fall through to a generic error
    }
    return new ApiError(
      response.status,
      'http_error',
      `${method.toUpperCase()} ${path} failed with ${response.status}`,
      extra,
    );
  }

  async function call<T>(
    method: Method,
    path: string,
    schema: z.ZodType<T> | null,
    options: CallOptions = {},
  ): Promise<T> {
    let token = options.auth && tokens ? await tokens.accessToken() : null;
    if (options.auth && !token) throw new ApiError(401, 'unauthenticated', 'Sign in to continue.');
    let response = await send(method, path, options, token);
    if (response.status === 401 && options.auth && tokens) {
      const error = await toError(response, method, path);
      if (error.code !== 'token_expired') throw error;
      token = await tokens.refresh();
      if (!token) throw error;
      response = await send(method, path, options, token);
    }
    if (!response.ok) throw await toError(response, method, path);
    if (schema === null) return undefined as T;
    const parsed = schema.safeParse(await response.json());
    if (!parsed.success)
      throw new ApiError(response.status, 'bad_response', `${path} returned an unexpected payload`);
    return parsed.data;
  }

  const e = endpoints;
  return {
    getHealth: () => call('get', e.health.path, healthSchema),
    authOptions: () => call('get', e.authOptions.path, authOptionsSchema),
    register: (body: RegisterBody) => call('post', e.register.path, acceptedSchema, { body }),
    verify: (body: VerifyBody) => call('post', e.verify.path, sessionSchema, { body }),
    signIn: (body: SignInBody) => call('post', e.signIn.path, sessionSchema, { body }),
    refresh: (refreshToken: string) =>
      call('post', e.refresh.path, sessionSchema, { body: { refresh_token: refreshToken } }),
    signOut: (everywhere = false) =>
      call<undefined>('post', e.signOut.path, null, { body: { everywhere }, auth: true }),
    forgotPassword: (body: ForgotPasswordBody) =>
      call('post', e.forgotPassword.path, acceptedSchema, { body }),
    resetPassword: (body: ResetPasswordBody) => call('post', e.resetPassword.path, sessionSchema, { body }),
    oauthAuthorize: (provider: string, codeChallenge: string) =>
      call(
        'get',
        e.oauthAuthorize.path.replace('{provider}', encodeURIComponent(provider)),
        oauthStartSchema,
        {
          query: { code_challenge: codeChallenge },
        },
      ),
    oauthExchange: (body: OAuthExchangeBody) => call('post', e.oauthExchange.path, sessionSchema, { body }),
    me: () => call('get', e.me.path, accountSchema, { auth: true }),
    updateMe: (body: { language: AppLanguage }) =>
      call('patch', e.updateMe.path, accountSchema, { body, auth: true }),
    confirmEligibility: (body: EligibilityBody) =>
      call('post', e.confirmEligibility.path, accountSchema, { body, auth: true }),
    legal: (kind: LegalKind, locale: AppLanguage) =>
      call('get', e.legal.path.replace('{kind}', kind), legalDocumentSchema, { query: { locale } }),
  };
}

export type ApiClient = ReturnType<typeof createApiClient>;
