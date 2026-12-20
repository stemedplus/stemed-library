/* STEMEd+ Library search: filters and sorts the work cards already in the page. Filters are kept in the address
 * (?q=…&col=…&kind=…&year=…&free=1&new=1&sort=…) so a search can be shared or bookmarked. */
(function () {
  'use strict';
  var $ = function (id) { return document.getElementById(id); };
  var host = $('works'), cards = Array.prototype.slice.call(host.querySelectorAll('.work')), total = cards.length;
  var newOnly = false, PAGE = 25, limit = PAGE;  // show 25 matching works at a time; "Show more" adds 25
  var monthAgo = new Date(Date.now() - 31 * 864e5).toISOString().slice(0, 10);

  function words(s) { return String(s || '').toLowerCase().split(/\s+/).filter(Boolean); }

  function apply(push, keepLimit) {
    if (!keepLimit) limit = PAGE;
    var q = words($('q').value), col = $('col').value, kind = $('kind').value, year = $('year').value, free = $('free').checked;
    var shown = 0;
    cards.forEach(function (c) {
      var d = c.dataset, ok = q.every(function (w) { return d.text.indexOf(w) >= 0; })
        && (!col || (' ' + d.cols + ' ').indexOf(' ' + col + ' ') >= 0)
        && (!kind || d.kind === kind) && (!year || d.year >= year) && (!free || d.file === '1')
        && (!newOnly || d.added >= monthAgo);
      c.hidden = !ok; c._match = ok; if (ok) shown++;
    });
    var by = $('sort').value;
    cards.slice().sort(function (a, b) {
      return by === 'title' ? a.dataset.title.localeCompare(b.dataset.title)
        : (b.dataset[by] || '').localeCompare(a.dataset[by] || '');
    }).forEach(function (c) { host.appendChild(c); });
    var n = 0;
    Array.prototype.forEach.call(host.children, function (c) { if (c._match) { n++; c.hidden = n > limit; } });
    $('more-row').hidden = shown <= limit;
    var left = shown - limit;
    $('more').textContent = left > PAGE ? 'Show ' + PAGE + ' more works (' + left + ' left)' : 'Show the last ' + left + ' work' + (left === 1 ? '' : 's');
    $('count').textContent = shown === total ? total + ' works' : shown + ' of ' + total + ' works';
    $('none').hidden = shown > 0;
    $('new').setAttribute('aria-pressed', newOnly ? 'true' : 'false');
    if (push) {
      var p = new URLSearchParams();
      if (new URLSearchParams(location.search).get('embed') === '1') p.set('embed', '1');
      if ($('q').value.trim()) p.set('q', $('q').value.trim());
      if (col) p.set('col', col); if (kind) p.set('kind', kind); if (year) p.set('year', year);
      if (free) p.set('free', '1'); if (newOnly) p.set('new', '1'); if (by !== 'added') p.set('sort', by);
      history.replaceState(null, '', location.pathname + (p.toString() ? '?' + p : '') + location.hash);
    }
  }

  var p = new URLSearchParams(location.search);
  $('q').value = p.get('q') || '';
  ['col', 'kind', 'year', 'sort'].forEach(function (k) { if (p.get(k)) $(k).value = p.get(k); });
  $('free').checked = p.get('free') === '1';
  newOnly = p.get('new') === '1' || location.hash === '#new';
  var timer;
  $('q').addEventListener('input', function () { clearTimeout(timer); timer = setTimeout(function () { apply(true); }, 150); });
  ['col', 'kind', 'year', 'sort', 'free'].forEach(function (k) { $(k).addEventListener('change', function () { apply(true); }); });
  $('new').addEventListener('click', function () { newOnly = !newOnly; apply(true); });
  $('more').addEventListener('click', function () { limit += PAGE; apply(false, true); });
  apply(false);
})();
