/* SANHO 三和磁磚 — site behaviour (no dependencies) */
(function () {
  'use strict';
  var d = document, w = window;
  function $(s, r) { return (r || d).querySelector(s); }
  function $$(s, r) { return Array.prototype.slice.call((r || d).querySelectorAll(s)); }

  /* ---------- header ---------- */
  var hdr = $('#hdr'), burger = $('#burger'), totop = $('#totop');
  function onScroll() {
    var y = w.pageYOffset || d.documentElement.scrollTop;
    if (hdr) hdr.classList.toggle('is-solid', y > 40);
    if (totop) totop.classList.toggle('is-on', y > 600);
  }
  w.addEventListener('scroll', onScroll, { passive: true });
  onScroll();
  function setMenu(open) {
    hdr.classList.toggle('is-open', open);
    d.body.classList.toggle('nav-open', open);
    burger.setAttribute('aria-expanded', open ? 'true' : 'false');
    burger.setAttribute('aria-label', open ? '關閉選單' : '開啟選單');
  }
  if (burger) {
    burger.addEventListener('click', function () { setMenu(!hdr.classList.contains('is-open')); });
    d.addEventListener('keydown', function (e) { if (e.key === 'Escape') setMenu(false); });
    $$('#nav a').forEach(function (a) { a.addEventListener('click', function () { setMenu(false); }); });
    w.addEventListener('resize', function () { if (w.innerWidth > 1100) setMenu(false); });
  }
  $$('.sub-toggle').forEach(function (b) {
    b.addEventListener('click', function () {
      var sub = b.parentNode.querySelector('.sub');
      b.setAttribute('aria-expanded', sub.classList.toggle('is-open') ? 'true' : 'false');
    });
  });
  if (totop) totop.addEventListener('click', function () { w.scrollTo({ top: 0, behavior: 'smooth' }); });

  /* ---------- hero carousel ---------- */
  (function () {
    var hero = $('#hero');
    if (!hero) return;
    var slides = $$('.hero-slide', hero), dots = $$('.hero-dots button', hero), i = 0, timer;
    if (slides.length < 2) return;
    function go(n) {
      i = (n + slides.length) % slides.length;
      slides.forEach(function (s, k) { s.classList.toggle('is-on', k === i); });
      dots.forEach(function (b, k) { b.classList.toggle('is-on', k === i); });
    }
    function play() { stop(); timer = setInterval(function () { go(i + 1); }, 6000); }
    function stop() { clearInterval(timer); }
    dots.forEach(function (b, k) { b.addEventListener('click', function () { go(k); play(); }); });
    var x0 = null;
    hero.addEventListener('touchstart', function (e) { x0 = e.touches[0].clientX; }, { passive: true });
    hero.addEventListener('touchend', function (e) {
      if (x0 === null) return;
      var dx = e.changedTouches[0].clientX - x0; x0 = null;
      if (Math.abs(dx) > 50) { go(i + (dx < 0 ? 1 : -1)); play(); }
    }, { passive: true });
    d.addEventListener('visibilitychange', function () { if (d.hidden) stop(); else play(); });
    if (!(w.matchMedia && w.matchMedia('(prefers-reduced-motion: reduce)').matches)) play();
  })();

  /* ---------- reveal on scroll ---------- */
  (function () {
    var els = $$('.sec-head, .card, .type-card, .mosaic-item, .intro-text, .facts, .about-text, .about-pic, .dealer, .era li');
    if (!('IntersectionObserver' in w) || !els.length) return;
    var io = new IntersectionObserver(function (entries) {
      entries.forEach(function (en) { if (en.isIntersecting) { en.target.classList.add('is-in'); io.unobserve(en.target); } });
    }, { rootMargin: '0px 0px -6% 0px' });
    var vh = w.innerHeight;
    els.forEach(function (el) {
      if (el.getBoundingClientRect().top < vh) return;   // already on screen: no animation
      el.classList.add('rv'); io.observe(el);
    });
  })();

  /* ---------- simple tab filters (works, catalogues, dealers) ---------- */
  function applyList(items, cat, q, empty) {
    var n = 0;
    items.forEach(function (el) {
      var okCat = !cat || (' ' + (el.getAttribute('data-cat') || '') + ' ').indexOf(' ' + cat + ' ') > -1;
      var okQ = !q || (el.getAttribute('data-q') || el.textContent).toLowerCase().indexOf(q) > -1;
      el.hidden = !(okCat && okQ);
      if (!el.hidden) { n++; el.classList.remove('rv'); }
    });
    if (empty) empty.hidden = n > 0;
  }
  $$('[data-tabs]').forEach(function (tabs) {
    var name = tabs.getAttribute('data-tabs');
    var isDealer = name === 'dealer';
    var items = isDealer ? $$('#dealers .dealer') : $$('[data-tab-target="' + name + '"] > *');
    var qInput = isDealer ? $('#dealer-q') : null, empty = isDealer ? $('#dealer-empty') : null, cat = '';
    function run() { applyList(items, cat, qInput ? qInput.value.trim().toLowerCase() : '', empty); }
    $$('.tab', tabs).forEach(function (b) {
      b.addEventListener('click', function () {
        cat = b.getAttribute('data-v');
        $$('.tab', tabs).forEach(function (x) { x.classList.toggle('is-on', x === b); });
        run();
      });
    });
    if (qInput) qInput.addEventListener('input', run);
  });

  /* ---------- product filter ---------- */
  (function () {
    var form = $('#filter');
    if (!form) return;
    var cards = $$('#series-grid .series-card'), count = $('#filter-count'), empty = $('#filter-empty');
    var hits = $('#model-hits'), q = $('#q'), state = { type: '', size: '', space: '', brand: '' };
    var models = [];
    try { models = JSON.parse($('#model-index').textContent); } catch (e) {}
    var root = (d.querySelector('link[rel="icon"]').getAttribute('href') || '').replace('assets/brand/favicon.png', '');

    function readHash() {
      (location.hash || '').replace(/^#/, '').split('&').forEach(function (kv) {
        var p = kv.split('=');
        if (p[0] in state) state[p[0]] = decodeURIComponent(p[1] || '');
      });
    }
    function paintChips() {
      $$('.chips', form).forEach(function (g) {
        var k = g.getAttribute('data-group');
        $$('.chip', g).forEach(function (c) { c.classList.toggle('is-on', c.getAttribute('data-v') === state[k]); });
      });
    }
    function run() {
      var term = q.value.trim().toLowerCase(), n = 0;
      cards.forEach(function (c) {
        var ok = (!state.type || c.getAttribute('data-type') === state.type) &&
                 (!state.brand || c.getAttribute('data-brand') === state.brand) &&
                 (!state.size || c.getAttribute('data-size') === state.size) &&
                 (!state.space || ('|' + c.getAttribute('data-space') + '|').indexOf('|' + state.space + '|') > -1) &&
                 (!term || c.getAttribute('data-q').indexOf(term) > -1);
        c.hidden = !ok;
        if (ok) { n++; c.classList.remove('rv'); }
      });
      // direct model matches
      hits.textContent = '';
      var mh = [];
      if (term.length >= 2) mh = models.filter(function (m) { return m.n.toLowerCase().indexOf(term) > -1; }).slice(0, 10);
      mh.forEach(function (m) {
        var a = d.createElement('a'); a.className = 'card prod-card'; a.href = root + m.h;
        var box = d.createElement('div'); box.className = 'card-img is-square';
        if (m.t) { var im = d.createElement('img'); im.src = root + 'assets/media/' + m.t; im.alt = m.n; im.loading = 'lazy'; box.appendChild(im); }
        var body = d.createElement('div'); body.className = 'card-body';
        var meta = d.createElement('p'); meta.className = 'card-meta'; meta.textContent = m.s;
        var h = d.createElement('h3'); h.textContent = m.n;
        body.appendChild(meta); body.appendChild(h); a.appendChild(box); a.appendChild(body); hits.appendChild(a);
      });
      hits.hidden = !mh.length;
      empty.hidden = n > 0 || mh.length > 0;
      count.textContent = (mh.length ? '符合型號 ' + mh.length + ' 款，' : '') + '符合系列 ' + n + ' 個';
    }
    form.addEventListener('click', function (e) {
      var chip = e.target.closest ? e.target.closest('.chip') : null;
      if (!chip) return;
      state[chip.parentNode.getAttribute('data-group')] = chip.getAttribute('data-v');
      paintChips(); run();
      try { history.replaceState(null, '', state.type ? '#type=' + state.type : location.pathname + location.search); } catch (err) {}
    });
    form.addEventListener('submit', function (e) { e.preventDefault(); });
    form.addEventListener('reset', function () {
      state = { type: '', size: '', space: '', brand: '' };
      setTimeout(function () { paintChips(); run(); }, 0);
    });
    q.addEventListener('input', run);
    w.addEventListener('hashchange', function () { state.type = ''; readHash(); paintChips(); run(); });
    readHash(); paintChips(); run();
  })();

  /* ---------- lightbox ---------- */
  (function () {
    var lb = $('#lb');
    if (!lb) return;
    var img = $('img', lb), cap = $('figcaption', lb), cnt = $('.lb-count', lb), set = [], i = 0, last = null;
    function show(n) {
      i = (n + set.length) % set.length;
      img.src = set[i].getAttribute('href');
      img.alt = cap.textContent = set[i].getAttribute('data-cap') || '';
      cnt.textContent = (i + 1) + ' / ' + set.length;
      var nx = set[(i + 1) % set.length];
      if (nx && set.length > 1) { new Image().src = nx.getAttribute('href'); }
    }
    function open(a) {
      set = $$('[data-lb="' + a.getAttribute('data-lb') + '"]');
      last = a; lb.hidden = false; d.body.style.overflow = 'hidden';
      lb.classList.toggle('is-single', set.length < 2);
      show(set.indexOf(a)); $('.lb-x', lb).focus();
    }
    function close() { lb.hidden = true; d.body.style.overflow = ''; img.removeAttribute('src'); if (last) last.focus(); }
    d.addEventListener('click', function (e) {
      var a = e.target.closest ? e.target.closest('[data-lb]') : null;
      if (a) { e.preventDefault(); open(a); }
    });
    $('.lb-x', lb).addEventListener('click', close);
    $('.lb-prev', lb).addEventListener('click', function () { show(i - 1); });
    $('.lb-next', lb).addEventListener('click', function () { show(i + 1); });
    lb.addEventListener('click', function (e) { if (e.target === lb || e.target.tagName === 'FIGURE') close(); });
    d.addEventListener('keydown', function (e) {
      if (lb.hidden) return;
      if (e.key === 'Escape') close();
      else if (e.key === 'ArrowLeft') show(i - 1);
      else if (e.key === 'ArrowRight') show(i + 1);
    });
    var x0 = null;
    lb.addEventListener('touchstart', function (e) { x0 = e.touches.length === 1 ? e.touches[0].clientX : null; }, { passive: true });
    lb.addEventListener('touchend', function (e) {
      if (x0 === null) return;
      var dx = e.changedTouches[0].clientX - x0; x0 = null;
      if (Math.abs(dx) > 60 && set.length > 1) show(i + (dx < 0 ? 1 : -1));
    }, { passive: true });
  })();

  /* ---------- 用量試算 ---------- */
  d.querySelectorAll('[data-calc]').forEach(function (box) {
    var ping = parseFloat(box.dataset.ping) || 0, perBox = parseInt(box.dataset.box, 10) || 0, kg = parseFloat(box.dataset.kg) || 0;
    var area = box.querySelector('[data-calc-area]'), pcsIn = box.querySelector('[data-calc-pcs]');
    var unit = 'ping', loss = 5, M2_PER_PING = 3.305785;
    function out(k, v) { var el = box.querySelector('[data-calc-o="' + k + '"]'); if (el) el.textContent = v; }
    function fmt(n) { return n.toLocaleString('zh-TW'); }
    function run() {
      var pcs = 0;
      if (area) {
        var a = parseFloat(area.value);
        if (a > 0) pcs = Math.ceil((unit === 'm2' ? a / M2_PER_PING : a) * ping * (1 + loss / 100) - 1e-9);
      } else if (pcsIn) { pcs = Math.ceil(parseFloat(pcsIn.value) || 0); }
      if (!(pcs > 0) || !perBox) { out('pcs', '—'); out('box', '—'); out('kg', '—'); out('sum', ''); return; }
      var boxes = Math.ceil(pcs / perBox);
      out('pcs', fmt(pcs) + ' 片'); out('box', fmt(boxes) + ' 箱'); out('sum', '共 ' + fmt(boxes * perBox) + ' 片');
      if (kg) out('kg', fmt(Math.round(boxes * kg)) + ' 公斤');
    }
    function seg(attr, set) {
      box.querySelectorAll('[' + attr + ']').forEach(function (b) {
        b.addEventListener('click', function () {
          box.querySelectorAll('[' + attr + ']').forEach(function (x) { x.classList.toggle('is-on', x === b); });
          set(b.getAttribute(attr)); run();
        });
      });
    }
    seg('data-calc-unit', function (v) { unit = v; });
    seg('data-calc-loss', function (v) { loss = parseFloat(v) || 0; });
    [area, pcsIn].forEach(function (i) { if (i) i.addEventListener('input', run); });
  });
})();
