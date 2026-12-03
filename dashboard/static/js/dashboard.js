setInterval(function() {
  var el = document.getElementById('clock');
  if (el) el.textContent = new Date().toISOString();
}, 1000);

document.body.addEventListener('htmx:responseError', function(e) {
  if (e.detail.xhr.status === 401) location.href = '/ui/login';
});

async function refreshStats() {
  try {
    var r = await fetch('/ui/api/stats', {credentials: 'include'});
    if (!r.ok) return;
    var s = await r.json();
    document.querySelectorAll('[data-stat]').forEach(function(el) {
      var k = el.dataset.stat;
      if (k in s) el.textContent = s[k];
    });
  } catch (_) {}
}
setInterval(refreshStats, 5000);
