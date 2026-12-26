// Starts (ON=true) or ends (ON=false) a partner break as another TEST account (EMAIL, PASSWORD), as they
// would on their own phone: their only partner room. Loopback test services only (CIR-10).
var LOOPBACK = /^http:\/\/127\.0\.0\.1:\d+$/;
if (!LOOPBACK.test(API_URL)) throw new Error('API_URL must be the local test API');
if (ON !== 'true' && ON !== 'false') throw new Error('ON must be true or false');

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
var rooms = call('GET', '/v1/rooms', undefined, token).filter(function (room) {
  return room.kind === 'partner';
});
if (rooms.length !== 1) throw new Error('Expected one partner room for ' + EMAIL + ', found ' + rooms.length);
call('PUT', '/v1/rooms/' + rooms[0].id + '/break', { on_break: ON === 'true' }, token);
call('POST', '/v1/auth/sign-out', {}, token);
