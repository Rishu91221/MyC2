var term;
function initTerminal(deviceId) {
  term = new Terminal({convertEol: true, fontSize: 13, theme: {background: '#000'}});
  term.open(document.getElementById('terminal'));
  term.writeln('Connected to ' + deviceId);
  term.writeln('Type shell commands and press Enter.');
  var buf = '';
  term.onData(function(d) {
    if (d === '\r') {
      term.write('\r\n');
      sendCommand(buf);
      buf = '';
    } else if (d === '\u007f') {
      if (buf.length) { buf = buf.slice(0, -1); term.write('\b \b'); }
    } else {
      buf += d;
      term.write(d);
    }
  });
}
async function sendCommand(line) {
  if (!line) return;
  var payload = JSON.stringify({cmd: 'shell', args: {command: line}});
  var r = await fetch('/ui/api/devices/' + window.__DEVICE__ + '/commands', {
    method: 'POST', credentials: 'include',
    headers: {'Content-Type': 'application/json'},
    body: JSON.stringify({command: payload})
  });
  var j = await r.json();
  if (!j.ok) { term.writeln('ERROR: ' + JSON.stringify(j)); return; }
  var cid = j.command_id;
  var poll = setInterval(async function() {
    var lr = await fetch('/ui/api/devices/' + window.__DEVICE__ + '/commands', {credentials: 'include'});
    var list = await lr.json();
    var c = list.find(function(x){return x.command_id === cid});
    if (c && (c.status === 'acked' || c.status === 'failed')) {
      clearInterval(poll);
      if (c.result) term.writeln(c.result);
      else term.writeln('(no result)');
    }
  }, 2000);
}
