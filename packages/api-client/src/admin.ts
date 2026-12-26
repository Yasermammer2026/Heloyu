/**
 * Staff administration client (`/admin/v1`, Phase 3.8). Used only on the admin app's server: tokens live in
 * httpOnly cookies there and never reach the browser. Every endpoint is checked against openapi.json in
 * contract.test.ts, like the product client.
 */
import { z } from 'zod';

import { ApiError, errorSchema, matchingStatusSchema, reportCategorySchema } from './index.ts';

export const staffRoleSchema = z.enum(['support', 'moderator', 'operations', 'administrator']);
export type StaffRole = z.infer<typeof staffRoleSchema>;
export const STAFF_ROLES = staffRoleSchema.options;
export const permissionSchema = z.enum([
  'overview',
  'accounts',
  'support',
  'safety',
  'catalogue',
  'staff',
  'audit',
  'switches',
]);
export type Permission = z.infer<typeof permissionSchema>;

const tokensShape = {
  access_token: z.string(),
  refresh_token: z.string(),
  token_type: z.literal('bearer'),
  expires_in: z.number(),
};
export const staffTokensSchema = z.object(tokensShape);
export type StaffTokens = z.infer<typeof staffTokensSchema>;
export const staffSignInSchema = z.object({
  ...tokensShape,
  mfa: z.enum(['enrol', 'verify']),
  factor_id: z.string().nullable(),
});
export type StaffSignIn = z.infer<typeof staffSignInSchema>;
export const totpEnrolmentSchema = z.object({
  factor_id: z.string(),
  secret: z.string(),
  uri: z.string(),
  qr_code: z.string(),
});
export type TotpEnrolment = z.infer<typeof totpEnrolmentSchema>;
export const staffSchema = z.object({
  id: z.string(),
  email: z.string(),
  display_name: z.string(),
  role: staffRoleSchema,
  active: z.boolean(),
  created_at: z.string(),
});
export type StaffMember = z.infer<typeof staffSchema>;
export const staffMeSchema = staffSchema.extend({ permissions: z.array(permissionSchema) });
export type StaffMe = z.infer<typeof staffMeSchema>;

const countSchema = z.object({ key: z.string(), count: z.number() });
export const statsSchema = z.object({
  accounts: z.array(countSchema),
  open_cases: z.number(),
  urgent_cases: z.number(),
  appeals_waiting: z.number(),
  support_open: z.number(),
  waitlist: z.array(countSchema),
  universities_active: z.number(),
  memberships_active: z.number(),
});
export type Stats = z.infer<typeof statsSchema>;

const appealStatusSchema = z.enum(['submitted', 'upheld', 'overturned']);
export const adminRestrictionSchema = z.object({
  id: z.string(),
  reason: reportCategorySchema,
  message: z.string().nullable(),
  starts_at: z.string(),
  ends_at: z.string().nullable(),
  appeal: appealStatusSchema.nullable(),
});
export const adminAccountSchema = z.object({
  id: z.string(),
  email: z.string().nullable(),
  status: z.string(),
  language: z.string(),
  fictional: z.boolean(),
  created_at: z.string(),
  onboarded_at: z.string().nullable(),
  restriction: adminRestrictionSchema.nullable(),
  active_cases: z.number(),
});
export type AdminAccount = z.infer<typeof adminAccountSchema>;

export const caseStatusSchema = z.enum(['open', 'in_review', 'actioned', 'dismissed', 'closed']);
export type CaseStatus = z.infer<typeof caseStatusSchema>;
export const CASE_STATUSES = caseStatusSchema.options;
const caseSummaryShape = {
  id: z.string(),
  subject_id: z.string().nullable(),
  status: caseStatusSchema,
  severity: z.string(),
  reports: z.number(),
  opened_at: z.string(),
  updated_at: z.string(),
};
export const caseSummarySchema = z.object(caseSummaryShape);
export type CaseSummary = z.infer<typeof caseSummarySchema>;
export const caseDetailSchema = z.object({
  ...caseSummaryShape,
  resolution: z.string().nullable(),
  reports_list: z.array(
    z.object({
      category: reportCategorySchema,
      context: z.string(),
      details: z.string().nullable(),
      page: z.record(z.string(), z.string()).nullable(),
      hello: z.string().nullable(),
      created_at: z.string(),
    }),
  ),
  events: z.array(
    z.object({
      kind: z.string(),
      from_status: z.string().nullable(),
      to_status: z.string().nullable(),
      actor_type: z.string(),
      note: z.string().nullable(),
      created_at: z.string(),
    }),
  ),
  subject_status: z.string().nullable(),
  subject_restriction: adminRestrictionSchema.nullable(),
});
export type CaseDetail = z.infer<typeof caseDetailSchema>;

export const appealAdminSchema = z.object({
  id: z.string(),
  user_id: z.string(),
  restriction_id: z.string(),
  reason: reportCategorySchema,
  message: z.string(),
  status: appealStatusSchema,
  created_at: z.string(),
  restricted_by_you: z.boolean(),
});
export type AppealAdmin = z.infer<typeof appealAdminSchema>;

export const supportStatusSchema = z.enum(['open', 'answered', 'closed']);
export type SupportStatus = z.infer<typeof supportStatusSchema>;
export const supportAdminSchema = z.object({
  id: z.string(),
  user_id: z.string().nullable(),
  topic: z.string(),
  message: z.string(),
  status: supportStatusSchema,
  language: z.string(),
  created_at: z.string(),
});
export type SupportAdmin = z.infer<typeof supportAdminSchema>;

export const languageAdminSchema = z.object({
  code: z.string(),
  name: z.string(),
  native_name: z.string(),
  matching_status: matchingStatusSchema,
  waiting: z.number(),
  told: z.number(),
});
export type LanguageAdmin = z.infer<typeof languageAdminSchema>;

export const universityStatusSchema = z.enum(['active', 'paused']);
export const universityAdminSchema = z.object({
  id: z.string(),
  name: z.string(),
  short_name: z.string(),
  city: z.string().nullable(),
  country: z.string(),
  status: universityStatusSchema,
  domains: z.array(z.string()),
  invites: z.array(
    z.object({
      id: z.string(),
      slug: z.string(),
      label: z.string().nullable(),
      expires_at: z.string().nullable(),
      revoked_at: z.string().nullable(),
      attributions: z.number(),
    }),
  ),
  members: z.number(),
});
export type UniversityAdmin = z.infer<typeof universityAdminSchema>;

export const auditEventSchema = z.object({
  id: z.string(),
  occurred_at: z.string(),
  actor_type: z.string(),
  actor_id: z.string().nullable(),
  action: z.string(),
  subject_type: z.string().nullable(),
  subject_id: z.string().nullable(),
  details: z.record(z.string(), z.unknown()),
});
export type AuditEvent = z.infer<typeof auditEventSchema>;

/** Phase 4 matching overview: aggregates only. A null count means 1 to 4 people, hidden on purpose. */
const hiddenCount = z.number().nullable();
const groupCountSchema = z.object({ key: z.string(), count: hiddenCount });
export const switchNameSchema = z.enum(['matching', 'ai_profile']);
export type SwitchName = z.infer<typeof switchNameSchema>;
export const switchSchema = z.object({
  name: switchNameSchema,
  paused: z.boolean(),
  updated_at: z.string().nullable(),
});
export type Switch = z.infer<typeof switchSchema>;
export const matchingOverviewSchema = z.object({
  generated_at: z.string(),
  matching_enabled: z.boolean(),
  queue: z.array(
    z.object({
      format: z.enum(['partner', 'circle']),
      waiting: hiddenCount,
      paused: hiddenCount,
      median_wait_hours: z.number().nullable(),
      p90_wait_hours: z.number().nullable(),
    }),
  ),
  introductions_7d: z.array(groupCountSchema),
  partners_open: hiddenCount,
  /** Open partner rooms where someone is taking a break (CIR-10). */
  partners_on_break: hiddenCount.default(null),
  circles: z.object({
    open: hiddenCount,
    full: hiddenCount,
    seats_filled: hiddenCount,
    seats_total: hiddenCount,
  }),
  ai: z.object({
    provider: z.enum(['off', 'fake', 'openai']),
    paused: z.boolean(),
    calls_today: z.number().nullable(),
    daily_cap: z.number(),
    questions_today: z.number().nullable(),
    questions_cap: z.number(),
    pages_today: z.number().nullable(),
    pages_cap: z.number(),
    errors_today: z.number().nullable(),
    tokens_in_today: z.number().nullable(),
    tokens_out_today: z.number().nullable(),
    by_state: z.array(groupCountSchema),
  }),
  switches: z.array(switchSchema),
});
export type MatchingOverview = z.infer<typeof matchingOverviewSchema>;

const accepted = z.object({ status: z.literal('accepted') });

/** Every admin path, with its success status and response schema. Checked in contract.test.ts. */
export const adminEndpoints = {
  signIn: { method: 'post', path: '/admin/v1/auth/sign-in', status: 200, response: staffSignInSchema },
  enrol: { method: 'post', path: '/admin/v1/auth/mfa/enrol', status: 200, response: totpEnrolmentSchema },
  verify: { method: 'post', path: '/admin/v1/auth/mfa/verify', status: 200, response: staffTokensSchema },
  refresh: { method: 'post', path: '/admin/v1/auth/refresh', status: 200, response: staffTokensSchema },
  signOut: { method: 'post', path: '/admin/v1/auth/sign-out', status: 204, response: null },
  forgotPassword: {
    method: 'post',
    path: '/admin/v1/auth/password/forgot',
    status: 202,
    response: accepted,
  },
  setPassword: { method: 'post', path: '/admin/v1/auth/password/set', status: 204, response: null },
  me: { method: 'get', path: '/admin/v1/me', status: 200, response: staffMeSchema },
  stats: { method: 'get', path: '/admin/v1/stats', status: 200, response: statsSchema },
  matching: { method: 'get', path: '/admin/v1/matching', status: 200, response: matchingOverviewSchema },
  setSwitch: {
    method: 'put',
    path: '/admin/v1/switches/{name}',
    status: 200,
    response: z.array(switchSchema),
  },
  findAccount: {
    method: 'get',
    path: '/admin/v1/accounts/lookup',
    status: 200,
    response: adminAccountSchema,
  },
  cases: { method: 'get', path: '/admin/v1/cases', status: 200, response: z.array(caseSummarySchema) },
  caseDetail: { method: 'get', path: '/admin/v1/cases/{case_id}', status: 200, response: caseDetailSchema },
  moveCase: {
    method: 'post',
    path: '/admin/v1/cases/{case_id}/move',
    status: 200,
    response: caseDetailSchema,
  },
  restrict: {
    method: 'post',
    path: '/admin/v1/accounts/{user_id}/restriction',
    status: 201,
    response: adminAccountSchema,
  },
  lift: {
    method: 'post',
    path: '/admin/v1/restrictions/{restriction_id}/lift',
    status: 200,
    response: adminAccountSchema,
  },
  appeals: { method: 'get', path: '/admin/v1/appeals', status: 200, response: z.array(appealAdminSchema) },
  decideAppeal: {
    method: 'post',
    path: '/admin/v1/appeals/{appeal_id}/decision',
    status: 204,
    response: null,
  },
  support: { method: 'get', path: '/admin/v1/support', status: 200, response: z.array(supportAdminSchema) },
  updateSupport: {
    method: 'patch',
    path: '/admin/v1/support/{request_id}',
    status: 200,
    response: supportAdminSchema,
  },
  languages: {
    method: 'get',
    path: '/admin/v1/languages',
    status: 200,
    response: z.array(languageAdminSchema),
  },
  updateLanguage: {
    method: 'patch',
    path: '/admin/v1/languages/{code}',
    status: 200,
    response: languageAdminSchema,
  },
  universities: {
    method: 'get',
    path: '/admin/v1/universities',
    status: 200,
    response: z.array(universityAdminSchema),
  },
  addUniversity: {
    method: 'post',
    path: '/admin/v1/universities',
    status: 201,
    response: universityAdminSchema,
  },
  updateUniversity: {
    method: 'patch',
    path: '/admin/v1/universities/{university_id}',
    status: 200,
    response: universityAdminSchema,
  },
  addInvite: {
    method: 'post',
    path: '/admin/v1/universities/{university_id}/invites',
    status: 201,
    response: universityAdminSchema,
  },
  revokeInvite: {
    method: 'post',
    path: '/admin/v1/invites/{invite_id}/revoke',
    status: 200,
    response: universityAdminSchema,
  },
  audit: { method: 'get', path: '/admin/v1/audit', status: 200, response: z.array(auditEventSchema) },
  staff: { method: 'get', path: '/admin/v1/staff', status: 200, response: z.array(staffSchema) },
  createStaff: { method: 'post', path: '/admin/v1/staff', status: 201, response: staffSchema },
  updateStaff: { method: 'patch', path: '/admin/v1/staff/{member_id}', status: 200, response: staffSchema },
  resetMfa: { method: 'post', path: '/admin/v1/staff/{member_id}/reset-mfa', status: 204, response: null },
} as const;

type Method = 'get' | 'post' | 'patch' | 'put';

export interface AdminClientOptions {
  baseUrl: string;
  /** The staff access token (aal1 for the TOTP steps, aal2 for everything else); none before sign-in. */
  accessToken?: string | null;
  fetch?: typeof fetch;
  timeoutMs?: number;
}

export function createAdminClient({
  baseUrl,
  accessToken = null,
  fetch: fetchImpl = fetch,
  timeoutMs = 10_000,
}: AdminClientOptions) {
  const root = baseUrl.replace(/\/+$/, '');

  async function call<T>(
    method: Method,
    path: string,
    schema: z.ZodType<T> | null,
    options: { body?: unknown; query?: Record<string, string | undefined> } = {},
  ): Promise<T> {
    const headers: Record<string, string> = { Accept: 'application/json' };
    if (options.body !== undefined) headers['Content-Type'] = 'application/json';
    if (accessToken) headers.Authorization = `Bearer ${accessToken}`;
    const query = Object.entries(options.query ?? {}).filter(
      (entry): entry is [string, string] => entry[1] !== undefined && entry[1] !== '',
    );
    const search = query.length ? `?${new URLSearchParams(query).toString()}` : '';
    let response: Response;
    try {
      response = await fetchImpl(`${root}${path}${search}`, {
        method: method.toUpperCase(),
        headers,
        body: options.body === undefined ? null : JSON.stringify(options.body),
        signal: AbortSignal.timeout(timeoutMs),
        cache: 'no-store',
      });
    } catch (error) {
      const timedOut =
        error instanceof Error && (error.name === 'TimeoutError' || error.name === 'AbortError');
      throw new ApiError(0, timedOut ? 'timeout' : 'network_error', `${method.toUpperCase()} ${path} failed`);
    }
    if (!response.ok) {
      const parsed = errorSchema.safeParse(await response.json().catch(() => null));
      if (parsed.success) {
        const { code, message, fields, request_id } = parsed.data.error;
        throw new ApiError(response.status, code, message, { fields, requestId: request_id });
      }
      throw new ApiError(response.status, 'http_error', `${method.toUpperCase()} ${path} failed`);
    }
    if (schema === null) return undefined as T;
    const result = schema.safeParse(await response.json());
    if (!result.success)
      throw new ApiError(response.status, 'bad_response', `${path} returned an unexpected payload`);
    return result.data;
  }

  const e = adminEndpoints;
  const at = (path: string, name: string, value: string) =>
    path.replace(`{${name}}`, encodeURIComponent(value));
  return {
    signIn: (body: { email: string; password: string }) =>
      call('post', e.signIn.path, staffSignInSchema, { body }),
    enrol: () => call('post', e.enrol.path, totpEnrolmentSchema),
    verify: (body: { factor_id: string; code: string }) =>
      call('post', e.verify.path, staffTokensSchema, { body }),
    refresh: (refreshToken: string) =>
      call('post', e.refresh.path, staffTokensSchema, { body: { refresh_token: refreshToken } }),
    signOut: () => call<undefined>('post', e.signOut.path, null),
    forgotPassword: (body: { email: string; language: 'en' | 'ar' }) =>
      call('post', e.forgotPassword.path, accepted, { body }),
    setPassword: (body: { email: string; code: string; password: string }) =>
      call<undefined>('post', e.setPassword.path, null, { body }),
    me: () => call('get', e.me.path, staffMeSchema),
    stats: () => call('get', e.stats.path, statsSchema),
    matching: () => call('get', e.matching.path, matchingOverviewSchema),
    setSwitch: (name: SwitchName, body: { paused: boolean; reason?: string | null }) =>
      call('put', at(e.setSwitch.path, 'name', name), e.setSwitch.response, { body }),
    findAccount: (query: { email?: string | undefined; id?: string | undefined }) =>
      call('get', e.findAccount.path, adminAccountSchema, { query }),
    cases: (status?: CaseStatus) => call('get', e.cases.path, e.cases.response, { query: { status } }),
    caseDetail: (id: string) => call('get', at(e.caseDetail.path, 'case_id', id), caseDetailSchema),
    moveCase: (id: string, body: { to: CaseStatus; resolution?: string | null }) =>
      call('post', at(e.moveCase.path, 'case_id', id), caseDetailSchema, { body }),
    restrict: (
      userId: string,
      body: { reason: string; message?: string | null; days?: number | null; case_id?: string | null },
    ) => call('post', at(e.restrict.path, 'user_id', userId), adminAccountSchema, { body }),
    lift: (restrictionId: string) =>
      call('post', at(e.lift.path, 'restriction_id', restrictionId), adminAccountSchema),
    appeals: () => call('get', e.appeals.path, e.appeals.response),
    decideAppeal: (id: string, body: { outcome: 'upheld' | 'overturned'; note?: string | null }) =>
      call<undefined>('post', at(e.decideAppeal.path, 'appeal_id', id), null, { body }),
    support: (status?: SupportStatus) =>
      call('get', e.support.path, e.support.response, { query: { status } }),
    updateSupport: (id: string, status: SupportStatus) =>
      call('patch', at(e.updateSupport.path, 'request_id', id), supportAdminSchema, { body: { status } }),
    languages: () => call('get', e.languages.path, e.languages.response),
    updateLanguage: (code: string, matchingStatus: z.infer<typeof matchingStatusSchema>) =>
      call('patch', at(e.updateLanguage.path, 'code', code), languageAdminSchema, {
        body: { matching_status: matchingStatus },
      }),
    universities: () => call('get', e.universities.path, e.universities.response),
    addUniversity: (body: {
      name: string;
      short_name: string;
      country: string;
      city?: string | null;
      domains: string[];
    }) => call('post', e.addUniversity.path, universityAdminSchema, { body }),
    updateUniversity: (id: string, status: 'active' | 'paused') =>
      call('patch', at(e.updateUniversity.path, 'university_id', id), universityAdminSchema, {
        body: { status },
      }),
    addInvite: (universityId: string, body: { label?: string | null; days?: number | null }) =>
      call('post', at(e.addInvite.path, 'university_id', universityId), universityAdminSchema, { body }),
    revokeInvite: (inviteId: string) =>
      call('post', at(e.revokeInvite.path, 'invite_id', inviteId), universityAdminSchema),
    audit: (
      query: { action?: string | undefined; before?: string | undefined; limit?: string | undefined } = {},
    ) => call('get', e.audit.path, e.audit.response, { query }),
    staff: () => call('get', e.staff.path, e.staff.response),
    createStaff: (body: { email: string; display_name: string; role: StaffRole; language: 'en' | 'ar' }) =>
      call('post', e.createStaff.path, staffSchema, { body }),
    updateStaff: (id: string, body: { role?: StaffRole; active?: boolean }) =>
      call('patch', at(e.updateStaff.path, 'member_id', id), staffSchema, { body }),
    resetMfa: (id: string) => call<undefined>('post', at(e.resetMfa.path, 'member_id', id), null),
  };
}

export type AdminClient = ReturnType<typeof createAdminClient>;
