/* Supply Depot: update every app that already has an available update.
   Uses POST /api/system/services/update, the same call as one app. */
(function () {
  var MARK = 'cyberdeck-update-all'
  function dueFrom(list) {
    var out = []
    if (!Array.isArray(list)) return out
    for (var i = 0; i < list.length; i++) {
      var s = list[i]
      if (!s || !s.installed || s.is_link_tile) continue
      if (!s.available_update_version) continue
      out.push(s)
    }
    out.sort(function (a, b) {
      var aa = a.service_name === 'nomad_admin' ? 1 : 0
      var bb = b.service_name === 'nomad_admin' ? 1 : 0
      if (aa !== bb) return aa - bb
      return String(a.friendly_name || a.service_name).localeCompare(String(b.friendly_name || b.service_name))
    })
    return out
  }
  function boot() {
    var here = location.pathname === '/supply-depot'
    var old = document.getElementById(MARK)
    if (!here) {
      if (old) old.remove()
      return
    }
    if (old) return
    fetch('/api/system/services', { headers: { Accept: 'application/json' } })
      .then(function (r) { return r.json() })
      .then(function (list) {
        if (location.pathname !== '/supply-depot' || document.getElementById(MARK)) return
        var due = dueFrom(list)
        if (!due.length) return
        var bar = document.createElement('div')
        bar.id = MARK
        bar.setAttribute('style', 'position:fixed;right:16px;bottom:16px;z-index:80;background:#111;color:#fff;padding:12px 14px;border-radius:10px;max-width:380px;font:14px/1.4 sans-serif;box-shadow:0 8px 24px rgba(0,0,0,.35)')
        var btn = document.createElement('button')
        btn.type = 'button'
        btn.textContent = 'Install All Updates (' + due.length + ')'
        btn.setAttribute('style', 'background:#2563eb;color:#fff;border:0;padding:8px 12px;border-radius:6px;cursor:pointer')
        var log = document.createElement('pre')
        log.setAttribute('style', 'white-space:pre-wrap;margin:8px 0 0;max-height:220px;overflow:auto')
        bar.appendChild(btn)
        bar.appendChild(log)
        document.body.appendChild(bar)
        btn.addEventListener('click', function () {
          btn.disabled = true
          var i = 0
          log.textContent = 'Updating ' + due.length + ' app(s), one at a time.'
          function step() {
            if (i >= due.length) {
              log.textContent += '\nDone.'
              return
            }
            var s = due[i++]
            var label = s.friendly_name || s.service_name
            log.textContent += '\n' + i + '/' + due.length + ' ' + label + ' …'
            var url = s.is_custom ? '/api/system/services/custom/update' : '/api/system/services/update'
            var body = s.is_custom
              ? { service_name: s.service_name }
              : { service_name: s.service_name, target_version: s.available_update_version }
            fetch(url, {
              method: 'POST',
              headers: { 'Content-Type': 'application/json', Accept: 'application/json' },
              body: JSON.stringify(body)
            }).then(function (r) {
              return r.json().catch(function () { return {} }).then(function (j) { return { ok: r.ok, j: j } })
            }).then(function (res) {
              var msg = (res.j && (res.j.message || res.j.error)) || ''
              log.textContent += (res.ok && res.j.success !== false) ? ' ok' : ' failed' + (msg ? ': ' + msg : '')
              step()
            }).catch(function (err) {
              log.textContent += ' failed: ' + err
              step()
            })
          }
          step()
        })
      }).catch(function () {})
  }
  boot()
  setInterval(boot, 2000)
  window.cyberdeckUpdateDue = dueFrom
})()
