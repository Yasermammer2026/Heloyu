// Answers, as another TEST account (EMAIL, PASSWORD), the introduction the matching pass made for it: ANSWER is
// "accept" or "decline". Waits on the condition (each call is a real round trip to the test API), never a fixed
// sleep. Loopback test services only. Sets output.introduction to the introduction's id.
var LOOPBACK = /^http:\/\/127\.0\.0\.1:\d+$/;
if (!LOOPBACK.test(API_URL)) throw new Error('API_URL must be the local test API');
if (ANSWER !== 'accept' && ANSWER !== 'decline') throw new Error('ANSWER must be accept or decline');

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
var id = null;
for (var attempt = 0; attempt < 600 && !id; attempt++) {
  var formats = call('GET', '/v1/me/matching', undefined, token).formats;
  for (var i = 0; i < formats.length && !id; i++) {
    if (formats[i].introduction && formats[i].introduction.my_response === 'pending')
      id = formats[i].introduction.id;
  }
}
if (!id) throw new Error('No introduction for ' + EMAIL + ' yet');
call('POST', '/v1/introductions/' + id + '/' + ANSWER, {}, token); // Maestro's POST needs a body
call('POST', '/v1/auth/sign-out', {}, token);
output.introduction = id;
