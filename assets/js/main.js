/* Alvaro Lopez · main.js. No dependencies.
   Theme toggle, scroll reveal, stat count-up, details.xp height animation,
   scroll progress + experience timeline, tile tilt. Without IntersectionObserver
   the html.js class (which hides reveal targets) is removed so all content shows. */
(function () {
  'use strict';

  var root = document.documentElement;

  // Theme toggle (before the IntersectionObserver check). head.html applied any stored choice.
  var toggle = document.querySelector('.theme-toggle');
  if (toggle) {
    var dark = window.matchMedia ? window.matchMedia('(prefers-color-scheme: dark)') : null;
    var isDark = function () {
      var t = root.getAttribute('data-theme');
      return t ? t === 'dark' : !!(dark && dark.matches);
    };
    var sync = function () {
      var d = isDark();
      toggle.setAttribute('aria-pressed', d ? 'true' : 'false');
      Array.prototype.forEach.call(document.querySelectorAll('meta[name="theme-color"]'), function (m) {
        m.setAttribute('content', d ? '#1a1714' : '#faf8f4');
      });
    };
    toggle.hidden = false;
    sync();
    toggle.addEventListener('click', function () {
      var next = isDark() ? 'light' : 'dark';
      root.setAttribute('data-theme', next);
      try { localStorage.setItem('theme', next); } catch (e) {}
      sync();
    });
    if (dark && dark.addEventListener) {
      dark.addEventListener('change', function () { if (!root.getAttribute('data-theme')) sync(); });
    }
  }

  if (!('IntersectionObserver' in window)) {
    root.classList.remove('js');
    return;
  }

  var motion = window.matchMedia ? window.matchMedia('(prefers-reduced-motion: reduce)') : null;
  function reduced() { return !!(motion && motion.matches); }

  // Count-up for stats that are one plain number; others are left alone. Ends on the source text.
  var COUNT_RE = /^([^\d]*)(\d{1,3}(?:,\d{3})*|\d+)(\.\d+)?([^\d]*)$/;

  function countUp(stat) {
    var el = stat.querySelector('.stat-value');
    if (!el || reduced() || !window.requestAnimationFrame) return;
    var src = el.textContent;
    var m = COUNT_RE.exec(src);
    if (!m) return;
    var end = parseFloat(m[2].replace(/,/g, '') + (m[3] || ''));
    var decimals = m[3] ? m[3].length - 1 : 0;
    var grouped = m[2].indexOf(',') > -1;
    var shown = document.createElement('span');
    var spoken = document.createElement('span');
    shown.setAttribute('aria-hidden', 'true');
    spoken.className = 'sr-only';
    spoken.textContent = src;
    function fmt(n) {
      var s = n.toFixed(decimals).split('.');
      if (grouped) s[0] = s[0].replace(/\B(?=(\d{3})+$)/g, ',');
      return m[1] + s.join('.') + m[4];
    }
    shown.textContent = fmt(0);
    el.textContent = '';
    el.appendChild(shown);
    el.appendChild(spoken);
    var t0 = null;
    function frame(now) {
      if (t0 === null) t0 = now;
      var t = Math.min(1, (now - t0) / 1200);
      if (t < 1) {
        shown.textContent = fmt(end * (1 - Math.pow(1 - t, 3)));
        window.requestAnimationFrame(frame);
      } else {
        el.textContent = src;
      }
    }
    window.requestAnimationFrame(frame);
  }

  // Reveal once: add .is-visible the first time an element enters the viewport.
  try {
    var io = new IntersectionObserver(function (entries) {
      entries.forEach(function (entry) {
        // Already scrolled past (e.g. jump to #research): show at once.
        if (entry.isIntersecting || entry.boundingClientRect.bottom < 0) {
          entry.target.classList.add('is-visible');
          io.unobserve(entry.target);
          if (entry.target.classList.contains('stat')) countUp(entry.target);
        }
      });
    }); // no negative rootMargin: content near the page end must still reveal

    Array.prototype.forEach.call(document.querySelectorAll('.reveal, .rule'), function (el) {
      io.observe(el);
    });
    root.setAttribute('data-motion', 'on');
  } catch (err) {
    root.classList.remove('js');
  }

  // details.xp: animate height on open/close; native toggling is the fallback.
  var EASE = 'cubic-bezier(0.2, 0.65, 0.25, 1)';

  function setup(details) {
    var summary = details.querySelector('summary');
    if (!summary) return;

    summary.addEventListener('click', function (event) {
      if (reduced() || typeof details.animate !== 'function') return;
      event.preventDefault();

      var opening = details._target === undefined ? !details.open : !details._target;
      var from = details.getBoundingClientRect().height;
      if (details._anim) details._anim.cancel();

      details.open = opening;
      var to = details.getBoundingClientRect().height;
      details.open = true; // stay open while closing so the content is visible
      details._target = opening;
      details.style.overflow = 'hidden';

      var anim = details.animate(
        { height: [from + 'px', to + 'px'] },
        { duration: opening ? 320 : 260, easing: EASE }
      );
      details._anim = anim;

      if (opening) {
        var body = details.querySelector('.xp-body');
        if (body) body.animate({ opacity: [0, 1] }, { duration: 320, easing: 'ease-out' });
      }

      anim.onfinish = function () {
        details.open = opening;
        details.style.overflow = '';
        details._anim = null;
        details._target = undefined;
        schedule(); // row heights changed: recompute the timeline
      };
    });
  }

  Array.prototype.forEach.call(document.querySelectorAll('details.xp'), setup);

  // Scroll progress and experience timeline, one rAF-throttled update (kept under reduced motion).
  var list = document.querySelector('.xp-list');
  var rows = list ? list.querySelectorAll('.xp') : [];
  var bar = document.querySelector('.progress');
  var queued = false;

  function update() {
    queued = false;
    var max = root.scrollHeight - window.innerHeight;
    var p = max > 0 ? Math.min(1, Math.max(0, window.pageYOffset / max)) : 0;
    if (!rows.length) { if (bar) bar.style.setProperty('--progress', p); return; }
    var dot = parseFloat(getComputedStyle(rows[0], '::before').top) + 4;
    var tops = Array.prototype.map.call(rows, function (r) { return r.offsetTop; });
    var len = tops[tops.length - 1] - tops[0];
    var rect = list.getBoundingClientRect();
    var fill = Math.min(rect.height, Math.max(0, window.innerHeight * 0.7 - rect.top));
    if (bar) bar.style.setProperty('--progress', p);
    list.style.setProperty('--rail-len', len + 'px');
    list.style.setProperty('--rail', Math.min(len, Math.max(0, fill - dot)) + 'px');
    Array.prototype.forEach.call(rows, function (row, i) {
      if (tops[i] + dot <= fill) row.classList.add('is-lit');
    });
  }

  function schedule() {
    if (!queued && window.requestAnimationFrame) {
      queued = true;
      window.requestAnimationFrame(update);
    }
  }

  window.addEventListener('scroll', schedule, { passive: true });
  window.addEventListener('resize', schedule);
  window.addEventListener('load', schedule);
  Array.prototype.forEach.call(document.querySelectorAll('details.xp'), function (d) {
    d.addEventListener('toggle', schedule);
  });
  update();

  // Tile tilt: fine pointers only, not under reduced motion. Uses `rotate`, leaving transform/translate alone.
  if (window.matchMedia && matchMedia('(hover: hover) and (pointer: fine)').matches && !reduced()) {
    Array.prototype.forEach.call(document.querySelectorAll('a.tile'), function (tile) {
      tile.addEventListener('pointermove', function (e) {
        var r = tile.getBoundingClientRect();
        var x = (e.clientX - r.left) / r.width * 2 - 1;
        var y = (e.clientY - r.top) / r.height * 2 - 1;
        tile.classList.add('is-tilting');
        tile.style.rotate = (-y).toFixed(3) + ' ' + x.toFixed(3) + ' 0 ' + (Math.min(1, Math.hypot(x, y)) * 6).toFixed(2) + 'deg';
      });
      tile.addEventListener('pointerleave', function () {
        tile.classList.remove('is-tilting');
        tile.style.rotate = '';
      });
    });
  }
})();
