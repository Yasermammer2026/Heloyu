// Reads the newest 6-digit code sent to EMAIL from the TEST Mailpit (MAILPIT_URL, loopback only).
if (!/^http:\/\/127\.0\.0\.1:\d+$/.test(MAILPIT_URL))
  throw new Error('MAILPIT_URL must be the local test Mailpit');
const query = encodeURIComponent('to:"' + EMAIL + '"');
const found = json(http.get(MAILPIT_URL + '/api/v1/search?query=' + query).body).messages;
if (!found || found.length === 0) throw new Error('No e-mail to ' + EMAIL + ' yet');
const message = json(http.get(MAILPIT_URL + '/api/v1/message/' + found[0].ID).body);
const match = /\b(\d{6})\b/.exec(message.Text);
if (!match) throw new Error('No code in the e-mail to ' + EMAIL);
output.code = match[1];
