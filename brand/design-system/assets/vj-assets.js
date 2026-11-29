/* Vyasa Ji asset resolver.
   Mark any element with data-vj="<slot id>" (an <img>, or any element for a background image).
   VJAssets.bind() fills it with the final art if the manifest has it, otherwise the default drawn art.
   VJAssets.bind({ probe: true }) also looks in final/ for <ID>.webp|png|jpg|svg directly, so a
   showcase page reforms the moment a file is dropped in, even before sync.py is run.
   Needs manifest.js (window.VJ_MANIFEST) loaded first. */
(function () {
  var M = window.VJ_MANIFEST || { assets: [] };
  var byId = {};
  M.assets.forEach(function (a) { byId[a.id] = a; });
  var script = document.currentScript;
  var base = script ? script.src.replace(/[^\/]*$/, '') : '';
  var EXTS = ['webp', 'png', 'jpg', 'svg'];

  function apply(el, url, status) {
    if (el.tagName === 'IMG') el.src = url;
    else el.style.backgroundImage = 'url("' + url + '")';
    el.dataset.vjStatus = status;
    el.dispatchEvent(new CustomEvent('vj:asset', { bubbles: true, detail: { id: el.dataset.vj, status: status, url: url } }));
  }

  function probe(el, a) {
    var i = 0;
    (function next() {
      if (i >= EXTS.length) return apply(el, base + (a.default || a.placeholder), 'default');
      var url = base + 'final/' + a.id + '.' + EXTS[i++];
      var img = new Image();
      img.onload = function () { apply(el, url, 'final'); };
      img.onerror = next;
      img.src = url;
    })();
  }

  function bind(opts) {
    opts = opts || {};
    var root = opts.root || document;
    root.querySelectorAll('[data-vj]').forEach(function (el) {
      var a = byId[el.dataset.vj];
      if (!a) { el.dataset.vjStatus = 'missing'; return; }
      if (a.status === 'final' && a.final) apply(el, base + a.final, 'final');
      else if (opts.probe) probe(el, a);
      else apply(el, base + (a.default || a.placeholder), 'default');
    });
  }

  function src(id) {
    var a = byId[id];
    if (!a) return '';
    return base + (a.status === 'final' && a.final ? a.final : (a.default || a.placeholder));
  }

  window.VJAssets = { bind: bind, src: src, list: function () { return M.assets.slice(); } };
})();
