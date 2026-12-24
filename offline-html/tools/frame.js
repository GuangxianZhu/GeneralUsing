window.__blob64__ = parent.__blob64__;
window.__fill__ = function (i) { document.currentScript.previousElementSibling.textContent = parent.__blob64__(i); };
window.__jump__ = function (id) { var e = document.getElementById(decodeURIComponent(id)); if (e) e.scrollIntoView(); };
addEventListener('click', function (ev) {
  var a = ev.target.closest && ev.target.closest('a[href]'), h = a && a.getAttribute('href');
  if (!h || ev.defaultPrevented || /^[a-z]+:/i.test(h)) return;
  if (h[0] === '#') { ev.preventDefault(); if (h[1]) __jump__(h.slice(1)); else scrollTo(0, 0); return; }
  if (parent.__go__(h)) ev.preventDefault(); else a.target = '_top';
});
