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

export const levelSchema = z.enum(['unknown', 'beginner', 'a1', 'a2', 'b1', 'b2', 'c1', 'c2']);
export type Level = z.infer<typeof levelSchema>;
export const matchingStatusSchema = z.enum(['open', 'waitlist', 'closed']);
export type MatchingStatus = z.infer<typeof matchingStatusSchema>;
export const waitlistFormatSchema = z.enum(['partner', 'circle']);
export type WaitlistFormat = z.infer<typeof waitlistFormatSchema>;
export const scopeSchema = z.enum(['campus', 'students', 'country', 'world']);
export type Scope = z.infer<typeof scopeSchema>;

/** A catalogue language or dialect (LAN-01). Interface, matching and AI availability are separate (LAN-02). */
export const catalogueLanguageSchema = z.object({
  code: z.string(),
  name: z.string(),
  native_name: z.string(),
  script: z.string(),
  direction: z.enum(['ltr', 'rtl']),
  parent_code: z.string().nullable(),
  matching_status: matchingStatusSchema,
  ui_localized: z.boolean(),
  ai_supported: z.boolean(),
  level_scale: z.string(),
});
export type CatalogueLanguage = z.infer<typeof catalogueLanguageSchema>;
export const languagePageSchema = z.object({
  items: z.array(catalogueLanguageSchema),
  next_offset: z.number().int().nullable(),
});
export type LanguagePage = z.infer<typeof languagePageSchema>;
export const languageDetailSchema = catalogueLanguageSchema.extend({
  dialects: z.array(catalogueLanguageSchema),
});
export type LanguageDetail = z.infer<typeof languageDetailSchema>;
export const waitlistSchema = z.object({
  language: catalogueLanguageSchema,
  offered_language: catalogueLanguageSchema.nullable(),
  format: waitlistFormatSchema,
  level: levelSchema,
  scope: scopeSchema,
  joined_at: z.string(),
});
export type Waitlist = z.infer<typeof waitlistSchema>;
export const waitlistsSchema = z.array(waitlistSchema);

export const modeSchema = z.enum(['text', 'voice', 'video']);
export type Mode = z.infer<typeof modeSchema>;
export const timeSchema = z.enum(['mornings', 'afternoons', 'evenings', 'weekends']);
export type FreeTime = z.infer<typeof timeSchema>;
export const comfortSchema = z.enum(['anyone', 'women', 'men']);
export type Comfort = z.infer<typeof comfortSchema>;
export const genderSchema = z.enum(['woman', 'man', 'prefer_not']);
export type Gender = z.infer<typeof genderSchema>;
export const frequencySchema = z.enum(['weekly', 'few_times_a_week', 'daily']);
export type Frequency = z.infer<typeof frequencySchema>;
export const onboardingStepSchema = z.enum(['languages', 'you', 'rhythm', 'promise', 'questions']);
export type OnboardingStep = z.infer<typeof onboardingStepSchema>;

export const profileSchema = z.object({
  display_name: z.string().nullable(),
  home_region: z.string().nullable(),
  home_country: z.string().nullable(),
  days: z.string().nullable(),
  three_words: z.string().nullable(),
  gender: genderSchema.nullable(),
});
export type Profile = z.infer<typeof profileSchema>;
export const preferencesSchema = z.object({
  interests: z.array(z.string()),
  modes: z.array(modeSchema),
  formats: z.array(waitlistFormatSchema),
  usually_free: z.array(timeSchema),
  comfortable_with: comfortSchema,
  scope: scopeSchema,
  timezone: z.string(),
  frequency: frequencySchema.nullable(),
});
export type Preferences = z.infer<typeof preferencesSchema>;
export const onboardingSchema = z.object({
  step: onboardingStepSchema,
  languages: z.object({
    targets: z.array(
      z.object({ language: catalogueLanguageSchema, level: levelSchema, active: z.boolean() }),
    ),
    spoken: z.array(catalogueLanguageSchema),
    spoken_levels: z
      .record(z.string(), z.union([levelSchema, z.enum(['native', 'not_advanced'])]))
      .optional(),
  }),
  profile: profileSchema,
  preferences: preferencesSchema.nullable(),
  spark: z.boolean(),
});
export type Onboarding = z.infer<typeof onboardingSchema>;
export const namedSchema = z.object({ code: z.string(), name: z.string() });
export type Named = z.infer<typeof namedSchema>;
export const namedListSchema = z.array(namedSchema);

// --- Campus Connect (3.5) ---
export const universitySchema = z.object({
  id: z.string(),
  name: z.string(),
  short_name: z.string(),
  city: z.string().nullable(),
  country: z.string(), // the institution's verified country (ISO 3166-1 alpha-2)
});
export type University = z.infer<typeof universitySchema>;
export const inviteSchema = z.object({ university: universitySchema, valid: z.boolean() });
export type Invite = z.infer<typeof inviteSchema>;
export const attributionSchema = z.object({ university: universitySchema, attributed_at: z.string() });
export const campusCodeSchema = z.object({ university: universitySchema, expires_in: z.number().int() });
export const membershipSchema = z.object({
  university: universitySchema,
  status: z.enum(['active', 'expired']),
  verified_at: z.string(),
  expires_at: z.string(),
});
export type Membership = z.infer<typeof membershipSchema>;
export const campusSchema = z.object({
  membership: membershipSchema.nullable(),
  invite: attributionSchema.nullable(),
});
export type Campus = z.infer<typeof campusSchema>;

// --- Profile, visibility and settings (3.6) ---
export const visibilityTierSchema = z.enum(['hidden', 'matches', 'close']);
export type VisibilityTier = z.infer<typeof visibilityTierSchema>;
export const lineFieldSchema = z.enum([
  'home_country',
  'home_region',
  'days',
  'reason',
  'age',
  'three_words',
  'university',
]);
export type LineField = z.infer<typeof lineFieldSchema>;
export const profileLineSchema = z.object({
  field: lineFieldSchema,
  value: z.string().nullable(),
  visibility: visibilityTierSchema,
});
export type ProfileLine = z.infer<typeof profileLineSchema>;
export const photoSchema = z.object({
  width: z.number().int(),
  height: z.number().int(),
  updated_at: z.string(),
});
export type Photo = z.infer<typeof photoSchema>;
export const myProfileSchema = z.object({
  display_name: z.string().nullable(),
  active_language: catalogueLanguageSchema.nullable(),
  photo: photoSchema.nullable(),
  /** Who sees the photo (Phase 4); Hidden until the owner chooses. */
  photo_visibility: visibilityTierSchema,
  lines: z.array(profileLineSchema),
});
export type MyProfile = z.infer<typeof myProfileSchema>;
export const previewSchema = z.object({
  viewer: z.enum(['match', 'close']),
  display_name: z.string().nullable(),
  photo_shown: z.boolean(),
  lines: z.array(profileLineSchema),
});
export type Preview = z.infer<typeof previewSchema>;
/** Everything with a tier: the text lines and the photo. */
export type VisibilityField = LineField | 'photo';

// --- Questions about you (4.1) ---
export const questionCodeSchema = z.enum([
  'about_you',
  'talk_style',
  'enjoy_talking',
  'partner_qualities',
  'motivation',
  'frequency',
]);
export type QuestionCode = z.infer<typeof questionCodeSchema>;
export const answerStateSchema = z.enum(['draft', 'answered', 'not_sure']);
export type AnswerState = z.infer<typeof answerStateSchema>;
export const questionSchema = z.object({
  prompt: z.string().nullish(),
  source: z.string().nullish(),
  starters: z.array(z.string()).optional(),
  swaps: z.number().optional(),
  followup: z.boolean().optional(),
  code: questionCodeSchema,
  kind: z.enum(['text', 'choice', 'multi']),
  choices: z.array(z.string()),
  max_choices: z.number().int(),
  max_chars: z.number().int(),
});
export type Question = z.infer<typeof questionSchema>;
export const answerSchema = z.object({
  question: questionCodeSchema,
  state: answerStateSchema,
  text: z.string().nullable(),
  choices: z.array(z.string()),
  revision: z.number().int(),
});
export type Answer = z.infer<typeof answerSchema>;
export const questionsSchema = z.object({
  version: z.number().int(),
  questions: z.array(questionSchema),
  answers: z.array(answerSchema),
  notice_accepted: z.boolean().optional(),
  ready_for_matching: z.boolean(),
});
export type Questions = z.infer<typeof questionsSchema>;
export type AnswerBody = {
  displayed_prompt?: string;
  state: AnswerState;
  text?: string | null;
  choices?: string[];
  /** The revision this write replaces; 0 for a first answer. A stale one fails with 409 `answer_changed`. */
  revision: number;
};

// --- Optional AI help with the matching profile (4.2) ---
export const suggestionCategorySchema = z.enum([
  'topics',
  'communication',
  'motivations',
  'partner_preferences',
]);
export type SuggestionCategory = z.infer<typeof suggestionCategorySchema>;
export const suggestionsSchema = z.object({
  topics: z.array(z.string()),
  communication: z.array(z.string()),
  motivations: z.array(z.string()),
  partner_preferences: z.array(z.string()),
});
export type Suggestions = z.infer<typeof suggestionsSchema>;
export const aiProfileStateSchema = z.enum(['off', 'waiting', 'working', 'ready', 'unavailable']);
export type AiProfileState = z.infer<typeof aiProfileStateSchema>;
export const aiProfileSchema = z.object({
  consent: z.boolean(),
  /** False while the feature is switched off; the answers work just as well. */
  available: z.boolean(),
  state: aiProfileStateSchema,
  suggestions: suggestionsSchema,
  /** What the person removed; it stays removed. */
  removed: suggestionsSchema,
});
export type AiProfile = z.infer<typeof aiProfileSchema>;

// --- partner introductions (Phase 4.4) ---------------------------------------------------------------
export const matchFormatSchema = z.enum(['partner', 'circle']);
export type MatchFormat = z.infer<typeof matchFormatSchema>;
export type MatchingAction = 'start' | 'pause' | 'resume' | 'cancel';
export const myResponseSchema = z.enum(['pending', 'accepted', 'declined']);
export const introductionSummarySchema = z.object({
  id: z.string(),
  format: matchFormatSchema,
  expires_at: z.string(),
  my_response: myResponseSchema,
});
export const roomSummarySchema = z.object({
  id: z.string(),
  kind: matchFormatSchema,
  joined_at: z.string(),
  /** You are taking a break from this partnership (CIR-10). */
  on_break: z.boolean().default(false),
  /** Your partner is taking a break from it. */
  partner_on_break: z.boolean().default(false),
});
export type RoomSummary = z.infer<typeof roomSummarySchema>;
export const suggestionSchema = z.enum(['widen_scope', 'other_format', 'language_waitlist']);
export type MatchingSuggestion = z.infer<typeof suggestionSchema>;
export const formatStateSchema = z.object({
  format: matchFormatSchema,
  chosen: z.boolean(),
  state: z.enum(['idle', 'waiting', 'paused', 'matched']),
  paused_reason: z.enum(['self', 'expired_twice']).nullable(),
  waiting_since: z.string().nullable(),
  /** True only when it's true that nobody fits yet; never a count. */
  nobody_fits: z.boolean(),
  suggestions: z.array(suggestionSchema),
  introduction: introductionSummarySchema.nullable(),
  /** Your first room in this format (a partner: the first one not on a break). */
  room: roomSummarySchema.nullable(),
  /** Every current room in this format: partners not on a break first, then the ones on a break. */
  rooms: z.array(roomSummarySchema).default([]),
  /** You may ask to meet someone new in this format now. */
  exchange_only: z.boolean().optional(),
  backup_available: z.boolean().optional(),
  room_for_another: z.boolean().default(true),
  /** A partner: as many partners as Heloyu allows, breaks included. Say so calmly; offer no search. */
  at_cap: z.boolean().default(false),
});
export type FormatState = z.infer<typeof formatStateSchema>;
export const matchingSchema = z.object({
  circle_limit: z.number().int().positive(),
  partner_limit: z.number().int().positive(),
  available: z.boolean(),
  ready: z.boolean(),
  formats: z.array(formatStateSchema),
});
export type Matching = z.infer<typeof matchingSchema>;
const sectionMap = z.record(z.string(), z.string());
export const ownerPageSchema = z.object({
  state: z.enum(['empty', 'unavailable', 'draft', 'approved']),
  revision: z.number().int(),
  draft: sectionMap,
  published: sectionMap,
  tiers: z.record(z.string(), visibilityTierSchema),
  translations: z.record(z.string(), sectionMap),
});
export type OwnerPage = z.infer<typeof ownerPageSchema>;
export type PageChange = {
  action: 'prepare' | 'edit' | 'approve' | 'visibility' | 'rewrite' | 'remove';
  revision?: number;
  section?: string;
  text?: string;
  tier?: VisibilityTier;
};
export const personSchema = z.object({
  approved_page: sectionMap.optional(),
  user_id: z.string(),
  display_name: z.string().nullable(),
  hello: z.string().nullable(),
  photo_shown: z.boolean(),
  lines: z.array(z.object({ field: z.string(), value: z.string() })),
  /** A local test person (development only): show the "Test" label. */
  test: z.boolean(),
});
export type Person = z.infer<typeof personSchema>;
export const factSchema = z.object({ kind: z.string(), value: z.string().nullable() });
export type Fact = z.infer<typeof factSchema>;
export const introductionSchema = z.object({
  id: z.string(),
  format: matchFormatSchema,
  state: z.enum(['offered', 'accepted', 'declined', 'expired', 'cancelled']),
  my_response: myResponseSchema,
  created_at: z.string(),
  expires_at: z.string(),
  facts: z.array(factSchema),
  people: z.array(personSchema),
  room_id: z.string().nullable(),
  /** A forming circle only: how many said yes so far, never who. Null for partners. */
  said_yes: z.number().int().nullable(),
  size: z.number().int(),
  /** An invitation to a free seat in a circle that is already open. */
  seat: z.boolean(),
  circle_kind: z.enum(['exchange', 'same_language']).nullable().optional(),
  circle_languages: z.array(z.string()).optional(),
  immediate_backup: z.boolean().optional(),
  circle_members: z.number().int().nullable(),
});
export type Introduction = z.infer<typeof introductionSchema>;
export const helloSchema = z.object({ text: z.string().nullable() });

// --- rooms (Phase 4.6) ---------------------------------------------------------------------------------
export const openingQuestionSchema = z.object({ id: z.string(), text: z.string() });
export const roomMemberSchema = z.object({
  me: z.boolean(),
  person: personSchema,
  learning: z.object({ code: z.string(), level: z.string().nullable() }).nullable(),
  /** Whether you granted this member Close. */
  close: z.boolean(),
  /** Their IANA zone, only when both of you chose to show your local time. */
  time_zone: z.string().nullable(),
  /** A partner room: this member is taking a break. */
  on_break: z.boolean().default(false),
});
export type RoomMember = z.infer<typeof roomMemberSchema>;
/**
 * What a room's members share (CIR-09), computed on every read: member ids with target language and
 * level, interests every member you may see chose, and safe facts. Never private answers or AI tags.
 */
export const roomContextSchema = z.object({
  room_id: z.string(),
  kind: matchFormatSchema,
  circle_kind: z.string().nullable().optional(),
  second_language_code: z.string().nullable().optional(),
  language_code: z.string(),
  members: z.array(
    z.object({
      user_id: z.string(),
      learning: z.object({ code: z.string(), level: z.string().nullable() }).nullable(),
    }),
  ),
  shared_interests: z.array(z.string()),
  facts: z.array(factSchema),
});
export type RoomContext = z.infer<typeof roomContextSchema>;
export const roomSchema = z.object({
  id: z.string(),
  kind: matchFormatSchema,
  language: catalogueLanguageSchema,
  member_count: z.number().int(),
  capacity: z.number().int(),
  members: z.array(roomMemberSchema),
  circle_kind: z.string().nullable().optional(),
  second_language: catalogueLanguageSchema.nullable().optional(),
  opening_translations: z.record(z.string(), z.string()).optional(),
  missing_language: z.string().nullable().optional(),
  opening_question: openingQuestionSchema,
  muted: z.boolean(),
  /** A partner room: you are taking a break from it. */
  on_break: z.boolean().default(false),
  /** A partner room: your partner is taking a break. */
  ready: z.boolean().optional(),
  partner_ready: z.boolean().optional(),
  partner_on_break: z.boolean().default(false),
  created_at: z.string(),
  joined_at: z.string(),
  context: roomContextSchema,
});
export type Room = z.infer<typeof roomSchema>;
export const roomListItemSchema = z.object({
  id: z.string(),
  kind: matchFormatSchema,
  member_count: z.number().int(),
  others: z.array(personSchema),
  muted: z.boolean(),
  on_break: z.boolean().default(false),
  partner_on_break: z.boolean().default(false),
  created_at: z.string(),
  context: roomContextSchema,
});
export type RoomListItem = z.infer<typeof roomListItemSchema>;
export type Hello = z.infer<typeof helloSchema>;

export const quietHoursSchema = z.object({ enabled: z.boolean(), start: z.string(), end: z.string() });
export type QuietHours = z.infer<typeof quietHoursSchema>;
export const notificationsSchema = z.object({
  partner_messages: z.boolean(),
  circle_replies: z.boolean(),
  gathering_reminders: z.boolean(),
  reading_nudges: z.boolean(),
  new_introductions: z.boolean(),
});
export type Notifications = z.infer<typeof notificationsSchema>;
export const settingsSchema = z.object({
  matching_paused: z.boolean(),
  spark: z.boolean(),
  quiet_hours: quietHoursSchema,
  larger_text: z.boolean(),
  /** Show my local time in rooms, to people who show theirs too. Off by default. */
  share_local_time: z.boolean(),
  notifications: notificationsSchema,
  frequency: frequencySchema.nullable(),
  scope: scopeSchema.nullable(),
  home_country: z.string().nullable(),
});
export type Settings = z.infer<typeof settingsSchema>;
export interface SettingsBody {
  matching_paused?: boolean;
  spark?: boolean;
  quiet_hours?: QuietHours;
  larger_text?: boolean;
  share_local_time?: boolean;
  notifications?: Notifications;
  frequency?: Frequency;
  scope?: Scope;
  home_country?: string;
}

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

// --- safety (3.7) ---------------------------------------------------------------------------------
export const reportCategorySchema = z.enum([
  'harassment',
  'unwanted_sexual',
  'hate',
  'threats',
  'scam',
  'spam',
  'impersonation',
  'abusive_content',
  'misuse_of_learning',
  'underage',
  'other',
]);
export type ReportCategory = z.infer<typeof reportCategorySchema>;
export const REPORT_CATEGORIES = reportCategorySchema.options;
export const blockedPersonSchema = z.object({
  user_id: z.string(),
  display_name: z.string().nullable(),
  blocked_at: z.string(),
});
export type BlockedPerson = z.infer<typeof blockedPersonSchema>;
export const myReportSchema = z.object({
  id: z.string(),
  category: reportCategorySchema,
  created_at: z.string(),
  status: z.enum(['received', 'reviewing', 'closed']),
});
export type MyReport = z.infer<typeof myReportSchema>;
export type ReportBody = {
  user_id: string;
  category: ReportCategory;
  details?: string;
  also_block?: boolean;
  /** Where you met them. A room or introduction must be one you both are or were in; "hello" keeps
   * their hello as it read, and needs the room or introduction where you saw it. */
  context?: 'profile' | 'introduction' | 'room' | 'hello';
  room_id?: string;
  introduction_id?: string;
};
export const appealSchema = z.object({
  status: z.enum(['submitted', 'upheld', 'overturned']),
  created_at: z.string(),
  decided_at: z.string().nullable(),
  decision_note: z.string().nullable(),
});
export const restrictionSchema = z.object({
  restriction: z
    .object({
      reason: reportCategorySchema,
      message: z.string().nullable(),
      starts_at: z.string(),
      ends_at: z.string().nullable(),
      appeal: appealSchema.nullable(),
    })
    .nullable(),
});
export type MyRestriction = z.infer<typeof restrictionSchema>;
export const supportTopicSchema = z.enum(['account', 'safety', 'privacy', 'technical', 'other']);
export type SupportTopic = z.infer<typeof supportTopicSchema>;
export const SUPPORT_TOPICS = supportTopicSchema.options;
export const supportRequestSchema = z.object({
  id: z.string(),
  topic: supportTopicSchema,
  status: z.enum(['open', 'answered', 'closed']),
  created_at: z.string(),
});
export type SupportRequest = z.infer<typeof supportRequestSchema>;
export const fictionalPersonSchema = z.object({ user_id: z.string(), display_name: z.string() });
export type FictionalPerson = z.infer<typeof fictionalPersonSchema>;

// --- privacy (3.7) --------------------------------------------------------------------------------
export const consentKindSchema = z.enum([
  'terms',
  'privacy',
  'community_rules',
  'waitlist_contact',
  'ai_assist',
  'ai_profile',
]);
export type ConsentKind = z.infer<typeof consentKindSchema>;
export const consentSchema = z.object({
  kind: consentKindSchema,
  version: z.string().nullable(),
  source: z.string(),
  granted_at: z.string(),
  revoked_at: z.string().nullable(),
  optional: z.boolean(),
});
export type Consent = z.infer<typeof consentSchema>;
export const exportSchema = z.object({
  status: z.enum(['none', 'pending', 'ready', 'failed', 'expired']),
  requested_at: z.string().nullable(),
  ready_at: z.string().nullable(),
  expires_at: z.string().nullable(),
});
export type DataExport = z.infer<typeof exportSchema>;
export const exportLinkSchema = z.object({ path: z.string(), expires_at: z.string() });
export const deletionSchema = z.object({
  scheduled_for: z.string().nullable(),
  requested_at: z.string().nullable(),
});
export type Deletion = z.infer<typeof deletionSchema>;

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
  languages: { method: 'get', path: '/v1/languages', status: 200, response: languagePageSchema },
  language: { method: 'get', path: '/v1/languages/{code}', status: 200, response: languageDetailSchema },
  waitlists: { method: 'get', path: '/v1/me/waitlists', status: 200, response: waitlistsSchema },
  joinWaitlist: {
    method: 'put',
    path: '/v1/me/waitlists/{code}/{format}',
    status: 200,
    response: waitlistSchema,
  },
  leaveWaitlist: { method: 'delete', path: '/v1/me/waitlists/{code}/{format}', status: 204, response: null },
  onboarding: { method: 'get', path: '/v1/me/onboarding', status: 200, response: onboardingSchema },
  putLanguages: { method: 'put', path: '/v1/me/languages', status: 200, response: onboardingSchema },
  putProfile: { method: 'put', path: '/v1/me/profile', status: 200, response: onboardingSchema },
  putPreferences: { method: 'put', path: '/v1/me/preferences', status: 200, response: onboardingSchema },
  agreeOnboarding: {
    method: 'post',
    path: '/v1/me/onboarding/agree',
    status: 200,
    response: onboardingSchema,
  },
  completeOnboarding: {
    method: 'post',
    path: '/v1/me/onboarding/complete',
    status: 200,
    response: accountSchema,
  },
  interests: { method: 'get', path: '/v1/interests', status: 200, response: namedListSchema },
  countries: { method: 'get', path: '/v1/countries', status: 200, response: namedListSchema },
  matchUniversity: { method: 'get', path: '/v1/universities/match', status: 200, response: universitySchema },
  invite: { method: 'get', path: '/v1/invites/{slug}', status: 200, response: inviteSchema },
  attributeInvite: { method: 'put', path: '/v1/me/invite', status: 200, response: attributionSchema },
  campus: { method: 'get', path: '/v1/me/campus', status: 200, response: campusSchema },
  sendCampusCode: { method: 'post', path: '/v1/me/campus/code', status: 202, response: campusCodeSchema },
  verifyCampusCode: { method: 'post', path: '/v1/me/campus/verify', status: 200, response: campusSchema },
  leaveCampus: { method: 'delete', path: '/v1/me/campus', status: 204, response: null },
  profilePage: { method: 'post', path: '/v1/me/profile/page', status: 200, response: ownerPageSchema },
  myProfile: { method: 'get', path: '/v1/me/profile', status: 200, response: myProfileSchema },
  setVisibility: { method: 'put', path: '/v1/me/visibility/{field}', status: 200, response: myProfileSchema },
  previewProfile: { method: 'get', path: '/v1/me/profile/preview', status: 200, response: previewSchema },
  settings: { method: 'get', path: '/v1/me/settings', status: 200, response: settingsSchema },
  questions: { method: 'get', path: '/v1/me/questions', status: 200, response: questionsSchema },
  prepareQuestion: {
    method: 'post',
    path: '/v1/me/questions/{code}/prepare',
    status: 200,
    response: questionsSchema,
  },
  saveAnswer: { method: 'put', path: '/v1/me/questions/{code}', status: 200, response: answerSchema },
  removeAnswer: { method: 'delete', path: '/v1/me/questions/{code}', status: 204, response: null },
  aiProfile: { method: 'get', path: '/v1/me/ai-profile', status: 200, response: aiProfileSchema },
  setAiProfileConsent: {
    method: 'put',
    path: '/v1/me/ai-profile/notice',
    status: 200,
    response: aiProfileSchema,
  },
  removeSuggestion: {
    method: 'delete',
    path: '/v1/me/ai-profile/suggestions/{category}/{value}',
    status: 204,
    response: null,
  },
  restoreSuggestion: {
    method: 'put',
    path: '/v1/me/ai-profile/suggestions/{category}/{value}',
    status: 204,
    response: null,
  },
  updateSettings: { method: 'patch', path: '/v1/me/settings', status: 200, response: settingsSchema },
  matching: { method: 'get', path: '/v1/me/matching', status: 200, response: matchingSchema },
  changeMatching: {
    method: 'post',
    path: '/v1/me/matching/{format}/{action}',
    status: 200,
    response: matchingSchema,
  },
  introduction: {
    method: 'get',
    path: '/v1/introductions/{introduction_id}',
    status: 200,
    response: introductionSchema,
  },
  acceptIntroduction: {
    method: 'post',
    path: '/v1/introductions/{introduction_id}/accept',
    status: 200,
    response: introductionSchema,
  },
  keepWaiting: {
    method: 'post',
    path: '/v1/introductions/{introduction_id}/keep-waiting',
    status: 200,
    response: introductionSchema,
  },
  allowBackup: {
    method: 'post',
    path: '/v1/me/matching/circle/allow-backup',
    status: 200,
    response: matchingSchema,
  },
  declineIntroduction: {
    method: 'post',
    path: '/v1/introductions/{introduction_id}/decline',
    status: 200,
    response: introductionSchema,
  },
  withdrawIntroduction: {
    method: 'post',
    path: '/v1/introductions/{introduction_id}/withdraw',
    status: 200,
    response: introductionSchema,
  },
  introductionPhoto: {
    method: 'get',
    path: '/v1/introductions/{introduction_id}/people/{user_id}/photo',
    status: 200,
    response: null,
  }, // image/webp bytes
  endPartnership: { method: 'post', path: '/v1/me/partnership/end', status: 204, response: null },
  hello: { method: 'get', path: '/v1/me/hello', status: 200, response: helloSchema },
  rooms: { method: 'get', path: '/v1/rooms', status: 200, response: z.array(roomListItemSchema) },
  room: { method: 'get', path: '/v1/rooms/{room_id}', status: 200, response: roomSchema },
  muteRoom: { method: 'put', path: '/v1/rooms/{room_id}/mute', status: 204, response: null },
  setBreak: { method: 'put', path: '/v1/rooms/{room_id}/break', status: 204, response: null },
  leaveRoom: { method: 'post', path: '/v1/rooms/{room_id}/leave', status: 204, response: null },
  setClose: {
    method: 'put',
    path: '/v1/rooms/{room_id}/people/{user_id}/close',
    status: 204,
    response: null,
  },
  roomPhoto: {
    method: 'get',
    path: '/v1/rooms/{room_id}/people/{user_id}/photo',
    status: 200,
    response: null,
  }, // image/webp bytes
  saveHello: { method: 'put', path: '/v1/me/hello', status: 200, response: helloSchema },
  uploadPhoto: { method: 'put', path: '/v1/me/photo', status: 200, response: photoSchema },
  photo: { method: 'get', path: '/v1/me/photo', status: 200, response: null }, // image/webp bytes
  deletePhoto: { method: 'delete', path: '/v1/me/photo', status: 204, response: null },
  block: { method: 'post', path: '/v1/blocks', status: 204, response: null },
  unblock: { method: 'delete', path: '/v1/blocks/{user_id}', status: 204, response: null },
  blocks: { method: 'get', path: '/v1/me/blocks', status: 200, response: z.array(blockedPersonSchema) },
  report: { method: 'post', path: '/v1/reports', status: 201, response: myReportSchema },
  reports: { method: 'get', path: '/v1/me/reports', status: 200, response: z.array(myReportSchema) },
  restriction: { method: 'get', path: '/v1/me/restriction', status: 200, response: restrictionSchema },
  appeal: { method: 'post', path: '/v1/me/appeal', status: 201, response: restrictionSchema },
  askSupport: { method: 'post', path: '/v1/support', status: 201, response: supportRequestSchema },
  supportRequests: {
    method: 'get',
    path: '/v1/me/support',
    status: 200,
    response: z.array(supportRequestSchema),
  },
  fictionalPeople: {
    method: 'post',
    path: '/v1/dev/fictional-people',
    status: 201,
    response: z.array(fictionalPersonSchema),
  },
  consents: { method: 'get', path: '/v1/me/consents', status: 200, response: z.array(consentSchema) },
  revokeConsent: {
    method: 'post',
    path: '/v1/me/consents/{kind}/revoke',
    status: 200,
    response: z.array(consentSchema),
  },
  requestExport: { method: 'post', path: '/v1/me/export', status: 202, response: exportSchema },
  exportStatus: { method: 'get', path: '/v1/me/export', status: 200, response: exportSchema },
  exportLink: { method: 'post', path: '/v1/me/export/link', status: 200, response: exportLinkSchema },
  deletion: { method: 'get', path: '/v1/me/deletion', status: 200, response: deletionSchema },
  requestDeletion: { method: 'post', path: '/v1/me/deletion', status: 202, response: deletionSchema },
  cancelDeletion: { method: 'delete', path: '/v1/me/deletion', status: 204, response: null },
} as const;

export interface LanguageSearch {
  q?: string;
  locale?: AppLanguage;
  limit?: number;
  offset?: number;
}

export interface WaitlistBody {
  level: Level;
  scope?: Scope;
  /** A language the person can help with in return. */
  offered_language?: string | null;
  /** Permission to be told when the language opens; joining requires it. */
  contact_consent: true;
}

export interface LanguagesBody {
  targets: { code: string; level: Level }[];
  active: string;
  spoken: string[];
  spoken_levels: Record<string, Level | 'native' | 'not_advanced'>;
}

export interface ProfileBody {
  display_name: string;
  home_region?: string | null;
  days?: string | null;
  home_country: string;
  three_words?: string | null;
}

export interface PreferencesBody {
  interests: string[];
  modes: Mode[];
  formats: WaitlistFormat[];
  usually_free?: FreeTime[];
  comfortable_with?: Comfort;
  gender: Gender;
  scope?: Scope;
  timezone: string;
  frequency?: Frequency | null;
}

export interface AgreementBody {
  community_rules_version: string;
  notice_version: 'introductions-3';
}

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

type Method = 'get' | 'post' | 'put' | 'patch' | 'delete';

interface CallOptions {
  body?: unknown;
  /** Multipart upload; fetch sets the boundary. */
  form?: FormData;
  query?: Record<string, string>;
  auth?: boolean;
  timeoutMs?: number;
}

const UPLOAD_TIMEOUT_MS = 60_000;

function suggestionPath(path: string, category: SuggestionCategory, value: string): string {
  return path.replace('{category}', category).replace('{value}', encodeURIComponent(value));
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
    if (options.body !== undefined && !options.form) headers['Content-Type'] = 'application/json';
    if (token) headers.Authorization = `Bearer ${token}`;
    const query = options.query ? `?${new URLSearchParams(options.query).toString()}` : '';
    try {
      return await fetchImpl(`${root}${path}${query}`, {
        method: method.toUpperCase(),
        headers,
        body: options.form ?? (options.body === undefined ? null : JSON.stringify(options.body)),
        signal: AbortSignal.timeout(options.timeoutMs ?? timeoutMs),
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

  /** Sends with the token, refreshing an expired one once; throws ApiError for any failure. */
  async function authorised(method: Method, path: string, options: CallOptions): Promise<Response> {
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
    return response;
  }

  const introductionPath = (path: string, id: string) =>
    path.replace('{introduction_id}', encodeURIComponent(id));
  const roomPath = (path: string, id: string, userId?: string) =>
    path.replace('{room_id}', encodeURIComponent(id)).replace('{user_id}', encodeURIComponent(userId ?? ''));

  async function call<T>(
    method: Method,
    path: string,
    schema: z.ZodType<T> | null,
    options: CallOptions = {},
  ): Promise<T> {
    const response = await authorised(method, path, options);
    if (schema === null) return undefined as T;
    const parsed = schema.safeParse(await response.json());
    if (!parsed.success)
      throw new ApiError(response.status, 'bad_response', `${path} returned an unexpected payload`);
    return parsed.data;
  }

  const e = endpoints;
  const waitlistPath = (code: string, format: WaitlistFormat) =>
    e.joinWaitlist.path.replace('{code}', encodeURIComponent(code)).replace('{format}', format);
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
    searchLanguages: ({ q = '', locale = 'en', limit = 50, offset = 0 }: LanguageSearch = {}) =>
      call('get', e.languages.path, languagePageSchema, {
        query: { q, locale, limit: String(limit), offset: String(offset) },
      }),
    language: (code: string, locale: AppLanguage = 'en') =>
      call('get', e.language.path.replace('{code}', encodeURIComponent(code)), languageDetailSchema, {
        query: { locale },
      }),
    waitlists: () => call('get', e.waitlists.path, waitlistsSchema, { auth: true }),
    joinWaitlist: (code: string, format: WaitlistFormat, body: WaitlistBody) =>
      call('put', waitlistPath(code, format), waitlistSchema, { body, auth: true }),
    leaveWaitlist: (code: string, format: WaitlistFormat) =>
      call<undefined>('delete', waitlistPath(code, format), null, { auth: true }),
    onboarding: () => call('get', e.onboarding.path, onboardingSchema, { auth: true }),
    putLanguages: (body: LanguagesBody) =>
      call('put', e.putLanguages.path, onboardingSchema, { body, auth: true }),
    putProfile: (body: ProfileBody) => call('put', e.putProfile.path, onboardingSchema, { body, auth: true }),
    putPreferences: (body: PreferencesBody) =>
      call('put', e.putPreferences.path, onboardingSchema, { body, auth: true }),
    agreeOnboarding: (body: AgreementBody) =>
      call('post', e.agreeOnboarding.path, onboardingSchema, { body, auth: true }),
    completeOnboarding: () => call('post', e.completeOnboarding.path, accountSchema, { auth: true }),
    interests: (locale: AppLanguage = 'en') =>
      call('get', e.interests.path, namedListSchema, { query: { locale } }),
    countries: (locale: AppLanguage = 'en') =>
      call('get', e.countries.path, namedListSchema, { query: { locale } }),
    matchUniversity: (email: string) =>
      call('get', e.matchUniversity.path, universitySchema, { query: { email } }),
    invite: (slug: string) =>
      call('get', e.invite.path.replace('{slug}', encodeURIComponent(slug)), inviteSchema),
    attributeInvite: (slug: string) =>
      call('put', e.attributeInvite.path, attributionSchema, { body: { slug }, auth: true }),
    campus: () => call('get', e.campus.path, campusSchema, { auth: true }),
    sendCampusCode: (email: string) =>
      call('post', e.sendCampusCode.path, campusCodeSchema, { body: { email }, auth: true }),
    verifyCampusCode: (code: string) =>
      call('post', e.verifyCampusCode.path, campusSchema, { body: { code }, auth: true }),
    leaveCampus: () => call<undefined>('delete', e.leaveCampus.path, null, { auth: true }),
    profilePage: (body: PageChange) =>
      call('post', e.profilePage.path, ownerPageSchema, { body, auth: true }),
    myProfile: () => call('get', e.myProfile.path, myProfileSchema, { auth: true }),
    setVisibility: (field: VisibilityField, visibility: VisibilityTier) =>
      call('put', e.setVisibility.path.replace('{field}', field), myProfileSchema, {
        body: { visibility },
        auth: true,
      }),
    previewProfile: (viewer: 'match' | 'close') =>
      call('get', e.previewProfile.path, previewSchema, { query: { as: viewer }, auth: true }),
    settings: () => call('get', e.settings.path, settingsSchema, { auth: true }),
    questions: () => call('get', e.questions.path, questionsSchema, { auth: true }),
    prepareQuestion: (code: QuestionCode, action: 'show' | 'swap' | 'easy') =>
      call('post', e.prepareQuestion.path.replace('{code}', code), questionsSchema, {
        query: { action },
        auth: true,
      }),
    saveAnswer: (code: QuestionCode, body: AnswerBody) =>
      call('put', e.saveAnswer.path.replace('{code}', code), answerSchema, { body, auth: true }),
    removeAnswer: (code: QuestionCode, revision: number) =>
      call<undefined>('delete', e.removeAnswer.path.replace('{code}', code), null, {
        query: { revision: String(revision) },
        auth: true,
      }),
    aiProfile: () => call('get', e.aiProfile.path, aiProfileSchema, { auth: true }),
    setAiProfileConsent: (enabled: boolean, delete_answers = false) =>
      call('put', e.setAiProfileConsent.path, aiProfileSchema, {
        body: { enabled, version: 'introductions-3', delete_answers },
        auth: true,
      }),
    removeSuggestion: (category: SuggestionCategory, value: string) =>
      call<undefined>('delete', suggestionPath(e.removeSuggestion.path, category, value), null, {
        auth: true,
      }),
    restoreSuggestion: (category: SuggestionCategory, value: string) =>
      call<undefined>('put', suggestionPath(e.restoreSuggestion.path, category, value), null, { auth: true }),
    updateSettings: (body: SettingsBody) =>
      call('patch', e.updateSettings.path, settingsSchema, { body, auth: true }),
    matching: () => call('get', e.matching.path, matchingSchema, { auth: true }),
    changeMatching: (format: MatchFormat, action: MatchingAction) =>
      call(
        'post',
        e.changeMatching.path.replace('{format}', format).replace('{action}', action),
        matchingSchema,
        { auth: true },
      ),
    introduction: (id: string) =>
      call('get', introductionPath(e.introduction.path, id), introductionSchema, { auth: true }),
    acceptIntroduction: (id: string) =>
      call('post', introductionPath(e.acceptIntroduction.path, id), introductionSchema, { auth: true }),
    keepWaiting: (id: string) =>
      call('post', introductionPath(e.keepWaiting.path, id), introductionSchema, { auth: true }),
    allowBackup: () => call('post', e.allowBackup.path, matchingSchema, { auth: true }),
    declineIntroduction: (id: string) =>
      call('post', introductionPath(e.declineIntroduction.path, id), introductionSchema, { auth: true }),
    /** "Take it back": a yes becomes undecided again while the introduction is open. */
    withdrawIntroduction: (id: string) =>
      call('post', introductionPath(e.withdrawIntroduction.path, id), introductionSchema, { auth: true }),
    /** Another participant's photo bytes (WebP), only while their photo tier allows it. */
    introductionPhoto: async (id: string, userId: string): Promise<ArrayBuffer> =>
      (
        await authorised(
          'get',
          introductionPath(e.introductionPhoto.path, id).replace('{user_id}', encodeURIComponent(userId)),
          { auth: true },
        )
      ).arrayBuffer(),
    /**
     * End a partnership. Name the room when you have more than one: without it, 409
     * `several_partnerships`. Ending nothing is not an error.
     */
    endPartnership: (roomId?: string) =>
      call<undefined>('post', e.endPartnership.path, null, {
        ...(roomId ? { body: { room_id: roomId } } : {}),
        auth: true,
      }),
    hello: () => call('get', e.hello.path, helloSchema, { auth: true }),
    /** Empty or null removes it. 422 `contact_details` / `too_long` / `hidden_characters` on `text`. */
    saveHello: (text: string | null) =>
      call('put', e.saveHello.path, helloSchema, { body: { text }, auth: true }),
    /** Your current rooms: your partner first, then your circle. */
    rooms: () => call('get', e.rooms.path, e.rooms.response, { auth: true }),
    /** 404 unless you are in it now. */
    room: (id: string, locale: AppLanguage = 'en') =>
      call('get', roomPath(e.room.path, id), roomSchema, { query: { locale }, auth: true }),
    /** Private: nobody else learns it. */
    muteRoom: (id: string, muted: boolean) =>
      call<undefined>('put', roomPath(e.muteRoom.path, id), null, { body: { muted }, auth: true }),
    /**
     * Start or end your own break from this partnership (CIR-10). Your partner sees it; the room stays.
     * 409 `not_a_partnership` for a circle.
     */
    setBreak: (id: string, onBreak: boolean | 'withdraw') =>
      call<undefined>('put', roomPath(e.setBreak.path, id), null, {
        body: onBreak === 'withdraw' ? { on_break: false, withdraw: true } : { on_break: onBreak },
        auth: true,
      }),
    /** Leaving a partner room ends the partnership; a circle carries on without you. */
    leaveRoom: (id: string) => call<undefined>('post', roomPath(e.leaveRoom.path, id), null, { auth: true }),
    /** Let this one person see your Close lines, or stop. */
    setClose: (id: string, userId: string, close: boolean) =>
      call<undefined>('put', roomPath(e.setClose.path, id, userId), null, { body: { close }, auth: true }),
    /** A member's photo bytes (WebP), only while their photo tier allows it. */
    roomPhoto: async (id: string, userId: string): Promise<ArrayBuffer> =>
      (await authorised('get', roomPath(e.roomPhoto.path, id, userId), { auth: true })).arrayBuffer(),
    /** `form` holds the picture under "photo" (in React Native: `{ uri, name, type }`). */
    uploadPhoto: (form: FormData) =>
      call('put', e.uploadPhoto.path, photoSchema, { form, auth: true, timeoutMs: UPLOAD_TIMEOUT_MS }),
    /** The person's own photo bytes (WebP), fetched with their token. */
    photo: async (): Promise<ArrayBuffer> =>
      (await authorised('get', e.photo.path, { auth: true })).arrayBuffer(),
    deletePhoto: () => call<undefined>('delete', e.deletePhoto.path, null, { auth: true }),
    block: (userId: string) =>
      call<undefined>('post', e.block.path, null, { body: { user_id: userId }, auth: true }),
    unblock: (userId: string) =>
      call<undefined>('delete', e.unblock.path.replace('{user_id}', encodeURIComponent(userId)), null, {
        auth: true,
      }),
    blocks: () => call('get', e.blocks.path, e.blocks.response, { auth: true }),
    report: (body: ReportBody) => call('post', e.report.path, myReportSchema, { body, auth: true }),
    reports: () => call('get', e.reports.path, e.reports.response, { auth: true }),
    restriction: () => call('get', e.restriction.path, restrictionSchema, { auth: true }),
    appeal: (message: string) =>
      call('post', e.appeal.path, restrictionSchema, { body: { message }, auth: true }),
    askSupport: (body: { topic: SupportTopic; message: string }) =>
      call('post', e.askSupport.path, supportRequestSchema, { body, auth: true }),
    supportRequests: () => call('get', e.supportRequests.path, e.supportRequests.response, { auth: true }),
    /** Development and test builds only; the server refuses it in production. */
    fictionalPeople: () => call('post', e.fictionalPeople.path, e.fictionalPeople.response, { auth: true }),
    consents: () => call('get', e.consents.path, e.consents.response, { auth: true }),
    revokeConsent: (kind: ConsentKind) =>
      call('post', e.revokeConsent.path.replace('{kind}', kind), e.revokeConsent.response, { auth: true }),
    requestExport: () => call('post', e.requestExport.path, exportSchema, { auth: true }),
    exportStatus: () => call('get', e.exportStatus.path, exportSchema, { auth: true }),
    /** A one-time download path (open `${baseUrl}${path}` in a browser before it expires). */
    exportLink: () => call('post', e.exportLink.path, exportLinkSchema, { auth: true }),
    deletion: () => call('get', e.deletion.path, deletionSchema, { auth: true }),
    requestDeletion: () =>
      call('post', e.requestDeletion.path, deletionSchema, { body: { confirm: true }, auth: true }),
    cancelDeletion: () => call<undefined>('delete', e.cancelDeletion.path, null, { auth: true }),
  };
}

export type ApiClient = ReturnType<typeof createApiClient>;
