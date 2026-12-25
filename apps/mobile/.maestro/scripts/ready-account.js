// Creates a ready account (verified, onboarded, active) through the real TEST API, the same calls the app makes,
// so flows that don't test sign-up or onboarding can start by signing in (auth-email, auth-arabic, onboarding,
// campus and journey keep driving those screens). Loopback test services only. Sets output.email/password.
// Optional env: TARGET (language code to practise, default ar), NAME (default Lina), LANGUAGE (app, default en),
// QUESTIONS ("not_sure", the default, answers the six questions about you with "Not sure yet" so the account is
// ready for matching; "none" leaves them for the flow, like an account from before Phase 4), START ("partner" or
// "circle": choose that format and start looking, so the account is someone the app user can be introduced to).
var LOOPBACK = /^http:\/\/127\.0\.0\.1:\d+$/;
if (!LOOPBACK.test(API_URL)) throw new Error('API_URL must be the local test API');
if (!LOOPBACK.test(MAILPIT_URL)) throw new Error('MAILPIT_URL must be the local test Mailpit');

var target = typeof TARGET === 'string' && TARGET ? TARGET : 'ar';
var name = typeof NAME === 'string' && NAME ? NAME : 'Lina';
var language = typeof LANGUAGE === 'string' && LANGUAGE ? LANGUAGE : 'en';
var pageExample = typeof PAGE_EXAMPLE === 'string' && PAGE_EXAMPLE === 'yes';
var questions = typeof QUESTIONS === 'string' && QUESTIONS ? QUESTIONS : 'not_sure';
if (questions !== 'not_sure' && questions !== 'none') throw new Error('QUESTIONS must be not_sure or none');
var start = typeof START === 'string' && START ? START : null;
if (start !== null && start !== 'partner' && start !== 'circle')
  throw new Error('START must be partner or circle');
if (start !== null && questions !== 'not_sure') throw new Error('START needs the questions answered');

function random(length) {
  var chars = 'ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789';
  var out = '';
  for (var i = 0; i < length; i++) out += chars.charAt(Math.floor(Math.random() * chars.length));
  return out;
}

function call(method, path, body, token) {
  var headers = { 'Content-Type': 'application/json' };
  if (token) headers.Authorization = 'Bearer ' + token;
  var options = { method: method, headers: headers };
  if (body !== undefined) options.body = JSON.stringify(body);
  var response = http.request(API_URL + path, options);
  if (response.status >= 300) throw new Error(method + ' ' + path + ' answered ' + response.status);
  return response.body ? json(response.body) : null;
}

var email = 'maestro.' + Date.now() + '.' + Math.floor(Math.random() * 1e6) + '@example.com';
var password = 'Maestro-' + random(16);
var binding = random(40);

var terms = call('GET', '/v1/legal/terms?locale=en').version;
var privacy = call('GET', '/v1/legal/privacy?locale=en').version;
var rules = call('GET', '/v1/legal/community_rules?locale=en').version;

call('POST', '/v1/auth/register', {
  email: email,
  password: password,
  date_of_birth: '1995-05-05',
  terms_version: terms,
  privacy_version: privacy,
  accept_terms: true,
  language: language,
  device_binding: binding,
});

// The code e-mail arrives within a second or two; each Mailpit request is a real round trip, so a bounded number
// of attempts waits on the condition without a fixed sleep.
var code = null;
var query = encodeURIComponent('to:"' + email + '"');
for (var attempt = 0; attempt < 400 && !code; attempt++) {
  var found = json(http.get(MAILPIT_URL + '/api/v1/search?query=' + query).body).messages;
  if (found && found.length > 0) {
    var message = json(http.get(MAILPIT_URL + '/api/v1/message/' + found[0].ID).body);
    var match = /\b(\d{6})\b/.exec(message.Text);
    if (match) code = match[1];
  }
}
if (!code) throw new Error('No code e-mail for the ready account');

var session = call('POST', '/v1/auth/verify', { email: email, code: code, device_binding: binding });
var token = session.access_token;
var levels = {};
var spoken = typeof SPOKEN === 'string' && SPOKEN ? SPOKEN : target === 'en' ? 'ar' : 'en';
levels[spoken] = 'native';
call(
  'PUT',
  '/v1/me/languages',
  { targets: [{ code: target, level: 'b1' }], active: target, spoken: [spoken], spoken_levels: levels },
  token,
);
var profile = { display_name: name, home_country: typeof TEST_COUNTRY === 'string' ? TEST_COUNTRY : 'GB' };
var why = language === 'ar' ? 'أريد أن أتحدث مع عائلتي' : 'I want to speak with my family';
call('PUT', '/v1/me/profile', profile, token);
call(
  'PUT',
  '/v1/me/preferences',
  {
    modes: ['text'],
    formats: [start || 'partner'],
    timezone: 'Europe/Dublin',
    scope: typeof TEST_COUNTRY === 'string' ? 'country' : 'world',
    gender: 'prefer_not',
    interests: ['family'],
  },
  token,
);
call(
  'POST',
  '/v1/me/onboarding/agree',
  { community_rules_version: rules, notice_version: 'introductions-2' },
  token,
);
var catalogue = call('GET', '/v1/me/questions', undefined, token).questions;
for (var i = 0; i < catalogue.length; i++) {
  var example =
    language === 'ar'
      ? {
          about_you: 'أستمع أولًا ثم أسأل عندما أشعر بالراحة',
          enjoy_talking: 'أحب الطبخ ووصفات العائلة والأفلام القديمة والكتب والقصص القصيرة',
          partner_qualities: 'شريك صبور يصحح لي بلطف',
        }
      : {
          about_you: 'I listen first and ask questions when comfortable',
          enjoy_talking: 'I like cooking family recipes old films and books of short stories',
          partner_qualities: 'A patient partner who corrects me gently',
        };
  var sample = pageExample ? example[catalogue[i].code] : null;
  call(
    'PUT',
    '/v1/me/questions/' + catalogue[i].code,
    catalogue[i].code === 'motivation'
      ? { state: 'answered', text: why, choices: ['family'], revision: 0 }
      : sample
        ? { state: 'answered', text: sample, revision: 0 }
        : { state: 'not_sure', revision: 0 },
    token,
  );
}
call('POST', '/v1/me/onboarding/complete', {}, token);
if (questions === 'none') {
  var stopped = call(
    'PUT',
    '/v1/me/ai-profile/notice',
    { enabled: false, delete_answers: true, version: 'introductions-2' },
    token,
  );
  if (stopped.consent !== false) throw new Error('Stop did not revoke processing');
}
if (typeof APPROVE_PAGE === 'string' && APPROVE_PAGE === 'yes') {
  var draft = call('POST', '/v1/me/profile/page', { action: 'prepare' }, token);
  if (draft.state !== 'draft') throw new Error('Expected a draft');
  var approved = call('POST', '/v1/me/profile/page', { action: 'approve', revision: draft.revision }, token);
  if (approved.state !== 'approved') throw new Error('Expected an approved page');
}
if (start !== null) call('POST', '/v1/me/matching/' + start + '/start', {}, token); // Maestro's POST needs a body
call('POST', '/v1/auth/sign-out', {}, token);

output.email = email;
output.password = password;
