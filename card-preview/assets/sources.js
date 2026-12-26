/* PaliVerse Dictionary Sources: Ven. Ñāṇadassana's terms at the top of the Dictionary View card, and the PTS dictionary
   under DPD. The card itself is made by PaliVerse Dictionary, which is not changed; this script adds to each card it draws. */
(function () {
  'use strict';
  var CFG = window.PVDS_CFG || {};
  var VEN = null, IDX = null, files = {};
  var LETTERS = 'a-zāīūṅñṭḍṇḷṃ';

  function esc(s) { return String(s == null ? '' : s).replace(/[&<>"]/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]; }); }
  function norm(s) { return String(s || '').normalize('NFC').toLowerCase().replace(/ṁ/g, 'ṃ').replace(/[’‘]/g, "'").trim(); }
  function has(o, k) { return !!o && Object.prototype.hasOwnProperty.call(o, k); }
  function get(name) {
    return fetch(CFG.data + name + '?v=' + encodeURIComponent(CFG.ver || '')).then(function (r) { if (!r.ok) { throw new Error(name + ' ' + r.status); } return r.json(); });
  }

  /* ---------- what the card shows ---------- */
  function lemmas(card) {
    var out = [];
    [].forEach.call(card.querySelectorAll('.pvd-lemma'), function (e) { var l = norm(e.textContent); if (l && out.indexOf(l) < 0) { out.push(l); } });
    return out;
  }
  function parts(card) {               /* the words a joined word or a compound is made of, as DPD gives them */
    var out = [], add = function (l) { l = norm(l); if (l && out.indexOf(l) < 0) { out.push(l); } };
    [].forEach.call(card.querySelectorAll('.pvd-part .pvd-small'), function (e) { add(e.textContent.replace(/^\(/, '').split(',')[0]); });
    [].forEach.call(card.querySelectorAll('.pvd-entry'), function (e) {
      if (e.textContent.indexOf('Compound:') < 0) { return; }
      [].forEach.call(e.querySelectorAll('.pvd-small'), function (s) {
        var m = s.textContent.match(/^Construction: ([^·]+)/);
        if (m) { m[1].split('+').forEach(function (p) { p = norm(p); if (new RegExp('^[' + LETTERS + ']{4,}$').test(p)) { add(p); } }); }
      });
    });
    return out;
  }
  function sentence() { var e = document.querySelector('.pvd-sent'); return e ? ' ' + norm(e.textContent).replace(/[^a-zα-ωά-ώ\u0100-\u024f]+/g, ' ') + ' ' : ''; }

  /* ---------- the Venerable ---------- */
  function rowsFor(key) { return has(VEN.lemma, key) ? VEN.lemma[key] : has(VEN.forms, key) ? VEN.forms[key] : []; }
  function text(row) { return (CFG.lang === 'el' && row[2]) ? row[2] : row[1]; }
  function fits(t, sent) {
    return !!sent && t.replace(/[\[(][^\])]*[\])]/g, ' ').split(/[;,\/]/).some(function (x) {
      var ws = norm(x).split(/[^a-zα-ωά-ώ\u0100-\u024f]+/).filter(function (w) { return w.length > 2; });
      return ws.length && ws.every(function (w) { return sent.indexOf(' ' + (w.length > 5 ? w.slice(0, -2) : w)) >= 0; });
    });
  }
  function terms(ids, sent, max) {
    var seen = {}, list = [];
    ids.forEach(function (i) { var t = text(VEN.rows[i]).trim(); if (!seen[t]) { seen[t] = 1; list.push({ t: t, ok: fits(t, sent) }); } });
    list = list.filter(function (x) { return x.ok; }).concat(list.filter(function (x) { return !x.ok; }));
    var h = list.slice(0, max).map(function (x) { return x.ok ? '<mark class="pvd-match">' + esc(x.t) + '</mark>' : esc(x.t); }).join(' <span class="pvds-dot">·</span> ');
    return h + (list.length > max ? ' <span class="pvd-small">+ ' + (list.length - max) + ' more</span>' : '');
  }
  function venerable(card, full) {
    var word = norm((card.querySelector('.pvd-word') || {}).textContent), ls = lemmas(card), sent = sentence();
    var groups = [], used = {}, max = full ? 50 : 5;
    (ls.length ? ls : [word]).forEach(function (l) {
      var ids = rowsFor(l).filter(function (i) { return !used[i]; });
      ids.forEach(function (i) { used[i] = 1; });
      if (ids.length) { groups.push([l, ids]); }
    });
    if (!groups.length && rowsFor(word).length) { groups.push([word, rowsFor(word)]); }
    var h = groups.map(function (g) {
      return '<div class="pvds-ven">' + (groups.length > 1 || (ls.length && g[0] !== ls[0]) ? '<span class="pvds-of">' + esc(g[0]) + '</span> ' : '') + terms(g[1], sent, max) + '</div>';
    }).join('');
    if (!groups.length) {
      var p = parts(card).filter(function (l) { return rowsFor(l).length; });
      h = p.map(function (l) { return '<div class="pvds-ven pvds-part"><span class="pvds-of">' + esc(l) + '</span> ' + terms(rowsFor(l), sent, 3) + '</div>'; }).join('');
      if (h) { h = '<div class="pvd-small">For the parts of this word:</div>' + h; }
    }
    return h ? '<div class="pvd-lbl">Ven. Ñāṇadassana</div>' + h : '';
  }

  /* ---------- PTS ---------- */
  function head(l) { return has(IDX.n, l) ? l : has(IDX.as, l) ? IDX.as[l] : ''; }
  function plain(t) { var d = document.createElement('div'); d.innerHTML = t.replace(/<br>/g, ' '); return d.textContent.replace(/\s+/g, ' ').trim(); }
  function brief(t, max) {             /* without the headword and the word history in square brackets */
    var s = plain(t.replace(/^<b>.*?<\/b>/, '')), gram = s.match(/^\s*(?:and [^\[(]*)?(\([^)]*\))/), depth = 0, i = s.indexOf('[');
    if (i >= 0 && i < 60) {
      for (; i < s.length; i++) { if (s[i] === '[') { depth++; } else if (s[i] === ']' && --depth === 0) { break; } }
      if (i < s.length - 3) { s = s.slice(i + 1); } else { gram = null; }
    } else { gram = null; }
    s = ((gram ? gram[1] + ' ' : '') + s.replace(/^[\s.,;:—-]+/, '')).trim();
    return s.length <= max ? s : s.slice(0, max).replace(/\s+\S*$/, '') + ' …';
  }
  function load(n) {
    if (!files[n]) { files[n] = get('pts/' + n + '.json').catch(function (e) { delete files[n]; throw e; }); }
    return files[n];
  }
  function pts(card, box, full) {
    var ls = lemmas(card), heads = [];
    (ls.length ? (full ? ls.slice(0, 4) : ls.slice(0, 1)) : []).forEach(function (l) { var h = head(l); if (h && heads.indexOf(h) < 0) { heads.push(h); } });
    if (!heads.length && full) { parts(card).forEach(function (l) { var h = head(l); if (h && heads.indexOf(h) < 0 && heads.length < 4) { heads.push(h); } }); }
    if (!heads.length) { return; }
    Promise.all(heads.map(function (h) { return load(IDX.n[h]).then(function (f) { return [h, f[h] || []]; }); })).then(function (all) {
      if (!box.isConnected) { return; }
      var h = '<div class="pvd-lbl">Dictionary — PTS</div>';
      all.forEach(function (x) {
        if (full) {
          h += '<div class="pvds-pts pvds-long">' + x[1].join('<br><br>') + '</div>';
        } else {
          var many = x[1].length > 1;
          h += '<div class="pvds-pts"><strong>' + esc(x[0]) + '</strong> ' + x[1].slice(0, 3).map(function (t, i) { return (many ? '<sup>' + (i + 1) + '</sup> ' : '') + esc(brief(t, many ? 95 : 190)); }).join('<br>') + '</div>';
        }
      });
      box.innerHTML = h;
      place(card);
    }).catch(function () { box.remove(); });
  }

  /* ---------- the card ---------- */
  function place(card) {               /* the card has grown: put it beside its word again (same rule as the Dictionary's) */
    var w = document.querySelector('.pvd-cur');
    if (!w || card.classList.contains('pvd-sheet')) { return; }
    var r = w.getBoundingClientRect(), ch = card.offsetHeight, y = r.bottom + window.scrollY + 2;
    if (r.bottom + ch + 12 > window.innerHeight && r.top > ch + 12) { y = r.top + window.scrollY - ch - 2; }
    card.style.top = y + 'px';
  }
  function fit(card) {
    var top = card.querySelector('.pvd-head');
    if (!top || card.hidden) { return; }
    var full = card.classList.contains('pvd-full'), grown = false;
    if (VEN && !card.querySelector('.pvds-top')) {
      var v = document.createElement('div');
      v.className = 'pvds-top';
      v.innerHTML = venerable(card, full);
      top.parentNode.insertBefore(v, top.nextSibling);
      grown = true;
    }
    if (IDX && !card.querySelector('.pvds-low')) {
      var b = document.createElement('div'), act = card.querySelector('.pvd-actions') || card.querySelector('.pvd-credit');
      b.className = 'pvds-low';
      card.insertBefore(b, act);
      var c = card.querySelector('.pvd-credit');
      if (c) { c.insertAdjacentHTML('beforeend', '<br><span class="pvds-credit">PTS Pali-English Dictionary © The Pali Text Society · CC BY-NC 3.0</span>'); }
      pts(card, b, full);
    }
    if (grown) { place(card); }
  }
  function start() {
    var card = document.querySelector('.pvd-card');
    if (!card) { return false; }
    new MutationObserver(function () { fit(card); }).observe(card, { childList: true });
    get('ven.json').then(function (d) { VEN = d; fit(card); }).catch(function () {});
    get('pts.json').then(function (d) { IDX = d; fit(card); }).catch(function () {});
    return true;
  }
  if (!start()) {
    var seen = new MutationObserver(function () { if (start()) { seen.disconnect(); } });
    seen.observe(document.body, { childList: true });
    setTimeout(function () { seen.disconnect(); }, 60000);
  }
})();
