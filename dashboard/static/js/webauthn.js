function b64urlToBuf(s) {
  s = s.replace(/-/g, '+').replace(/_/g, '/');
  var pad = s.length % 4 ? '='.repeat(4 - s.length % 4) : '';
  var bin = atob(s + pad);
  var buf = new Uint8Array(bin.length);
  for (var i = 0; i < bin.length; i++) buf[i] = bin.charCodeAt(i);
  return buf.buffer;
}
function bufToB64url(buf) {
  var bytes = new Uint8Array(buf);
  var s = '';
  for (var i = 0; i < bytes.length; i++) s += String.fromCharCode(bytes[i]);
  return btoa(s).replace(/\+/g, '-').replace(/\//g, '_').replace(/=+$/, '');
}

var waBtn = document.getElementById('wa-login');
if (waBtn) waBtn.addEventListener('click', async function() {
  var username = document.getElementById('wa-user').value.trim();
  if (!username) return;
  var cr = await fetch('/ui/login/webauthn/challenge', {
    method: 'POST', credentials: 'include',
    headers: {'Content-Type': 'application/json'},
    body: JSON.stringify({username: username})
  });
  var cj = await cr.json();
  if (!cj.challenge) { alert('challenge failed'); return; }
  var challenge = b64urlToBuf(cj.challenge);
  try {
    var cred = await navigator.credentials.get({
      publicKey: {
        challenge: challenge,
        rpId: cj.rpId,
        userVerification: 'preferred',
        timeout: 60000
      }
    });
    var payload = {
      rawId: bufToB64url(cred.rawId),
      clientDataJSON: bufToB64url(cred.response.clientDataJSON),
      authenticatorData: bufToB64url(cred.response.authenticatorData),
      signature: bufToB64url(cred.response.signature),
      userHandle: cred.response.userHandle ? bufToB64url(cred.response.userHandle) : null
    };
    var vr = await fetch('/ui/login/webauthn/verify', {
      method: 'POST', credentials: 'include',
      headers: {'Content-Type': 'application/json'},
      body: JSON.stringify(payload)
    });
    if (vr.ok) { location.href = '/ui/'; }
    else {
      var e = document.getElementById('login-error');
      e.textContent = 'Authentication failed';
      e.classList.remove('hidden');
    }
  } catch (err) {
    var e = document.getElementById('login-error');
    e.textContent = 'Error: ' + err.message;
    e.classList.remove('hidden');
  }
});

var keyBtn = document.getElementById('key-login');
if (keyBtn) keyBtn.addEventListener('click', async function() {
  var username = document.getElementById('key-user').value.trim();
  var key = document.getElementById('key-value').value;
  var r = await fetch('/ui/login/key', {
    method: 'POST', credentials: 'include',
    headers: {'Content-Type': 'application/json'},
    body: JSON.stringify({username: username, key: key})
  });
  if (r.ok) location.href = '/ui/';
  else {
    var e = document.getElementById('login-error');
    e.textContent = 'Invalid credentials';
    e.classList.remove('hidden');
  }
});
