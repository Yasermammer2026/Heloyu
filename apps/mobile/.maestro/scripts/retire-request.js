// Retire both test requests after asserting that declining preserved their place.
var LOOPBACK = /^http:\/\/127\.0\.0\.1:\d+$/;
if (!LOOPBACK.test(API_URL)) throw new Error('API_URL must be the local test API');
function call(method, path, body, token) {
  var headers = { 'Content-Type': 'application/json' };
  if (token) headers.Authorization = 'Bearer ' + token;
  var options = { method: method, headers: headers };
  if (body !== undefined) options.body = JSON.stringify(body);
  var response = http.request(API_URL + path, options);
  if (response.status >= 300) throw new Error(method + ' ' + path + ' answered ' + response.status);
  return response.body ? json(response.body) : null;
}

var token = call('POST', '/v1/auth/sign-in', { email: EMAIL, password: PASSWORD }).access_token;
var result = call('POST', '/v1/me/matching/partner/cancel', {}, token);
for (var index = 0; index < result.formats.length; index++) {
  if (result.formats[index].format === 'partner' && result.formats[index].state !== 'idle')
    throw new Error('Test partner request was not cancelled');
}
call('POST', '/v1/auth/sign-out', {}, token);
