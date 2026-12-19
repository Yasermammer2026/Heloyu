// A unique, reserved-domain address per run, so flows never share accounts (example.com never receives mail).
output.email = 'maestro.' + Date.now() + '.' + Math.floor(Math.random() * 1e6) + '@example.com';
