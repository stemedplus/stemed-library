/* Embedded mode, for showing this page inside a stemedplus.org page (an iframe), with ?embed=1 in its address.
 * - Hides this page's own STEMEd+ band and footer: the WordPress page around it has the real ones.
 * - Keeps links to this site's own pages inside the frame (adding embed=1), opens other STEMEd+ and outside pages
 *   in the whole window, and leaves links that already open a new tab (Knowledge Commons Works) as they are.
 * - Tells the page around it how tall this page is, so the frame can grow to fit (message "stemedplus-height").
 * Without ?embed=1 it does nothing. */
(function () {
  'use strict';
  var params = new URLSearchParams(location.search);
  if (params.get('embed') !== '1') return;
  var root = document.documentElement;
  root.classList.add('sp-embedded');
  var style = document.createElement('style');
  style.textContent = '.sp-embedded .sp-bar, .sp-embedded .sp-footer { display: none !important; }';
  document.head.appendChild(style);
  var PAGE = (document.currentScript && document.currentScript.getAttribute('data-page')) || 'page';
  var home = location.origin + location.pathname.replace(/\/(c\/[^/]+\/)?(index\.html)?$/, '/');

  function fix(a) {
    if (!a.href || a.target === '_blank' || a.getAttribute('href').charAt(0) === '#') return;
    var u;
    try { u = new URL(a.href, location.href); } catch (e) { return; }
    if (u.href.indexOf(home) === 0) { u.searchParams.set('embed', '1'); a.href = u.href; }
    else a.target = '_top';
  }
  // In a frame that grows to fit, the page inside never scrolls, so a jump to a place on the page ("#collections")
  // has to scroll the stemedplus.org page around it instead. scrollIntoView does that in today's browsers; the
  // message lets the page around it do it too ("stemedplus-scroll", the distance from the top of the frame).
  document.addEventListener('click', function (ev) {
    var a = ev.target.closest && ev.target.closest('a[href^="#"]');
    if (!a || a.getAttribute('href').length < 2) return;
    var target = document.getElementById(decodeURIComponent(a.getAttribute('href').slice(1)));
    if (!target) return;
    ev.preventDefault();
    target.scrollIntoView({ behavior: 'smooth', block: 'start' });
    if (window.parent !== window) {
      window.parent.postMessage({ type: 'stemedplus-scroll', page: PAGE, top: Math.round(target.getBoundingClientRect().top + window.scrollY) }, '*');
    }
  });

  // Opening another page of this site inside the frame (a subcollection, or back to the Library) leaves the
  // stemedplus.org page scrolled where it was, often at its footer. When this page was reached from one of this site's
  // own pages, bring the top of the frame into view: scrollIntoView for today's browsers, and the same
  // "stemedplus-scroll" message (distance 0, the top of the frame) for the page around it. A first visit is left alone.
  function toTop() {
    if (window.parent === window || !document.referrer || document.referrer.indexOf(home) !== 0) return;
    document.documentElement.scrollIntoView({ block: 'start' });
    window.parent.postMessage({ type: 'stemedplus-scroll', page: PAGE, top: 0 }, '*');
  }

  function fixAll(node) { Array.prototype.forEach.call((node || document).querySelectorAll('a[href]'), fix); }

  var last = 0;
  function tell() {
    var h = Math.ceil(document.body.getBoundingClientRect().height);  // the content, not the frame (which only grows)
    if (h !== last && window.parent !== window) { last = h; window.parent.postMessage({ type: 'stemedplus-height', page: PAGE, height: h }, '*'); }
  }
  function start() {
    fixAll();
    toTop();
    new MutationObserver(function (m) {
      m.forEach(function (r) { Array.prototype.forEach.call(r.addedNodes, function (n) { if (n.querySelectorAll) { if (n.matches && n.matches('a[href]')) fix(n); fixAll(n); } }); });
      tell();
    }).observe(document.body, { childList: true, subtree: true, attributes: true, attributeFilter: ['hidden', 'class', 'style'] });
    if (window.ResizeObserver) new ResizeObserver(tell).observe(document.body);
    window.addEventListener('load', tell);
    tell();
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', start); else start();
})();
