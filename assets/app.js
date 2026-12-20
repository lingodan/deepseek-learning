/* DeepSeek Papers — shared UI, local state, glossary popovers, filters. */
(function () {
  'use strict';

  const STORAGE_KEY = 'deeppapers:v1';
  const DEFAULT_STATE = {
    version: 1,
    theme: null,
    settings: { fontSize: 18, width: 'medium' },
    papers: {},
    terms: {},
    routes: {}
  };

  function freshPaper() {
    return { sections: [], favorites: [], note: '', quizDone: false, lastViewed: 0, lastView: 'l1', lastScroll: 0 };
  }

  function normalize(raw) {
    const out = JSON.parse(JSON.stringify(DEFAULT_STATE));
    if (!raw || typeof raw !== 'object') return out;
    out.theme = raw.theme === 'dark' || raw.theme === 'light' ? raw.theme : null;
    if (raw.settings && typeof raw.settings === 'object') {
      const n = Number(raw.settings.fontSize);
      out.settings.fontSize = Number.isFinite(n) ? Math.min(24, Math.max(15, n)) : 18;
      out.settings.width = ['narrow', 'medium', 'wide'].includes(raw.settings.width) ? raw.settings.width : 'medium';
    }
    if (raw.papers && typeof raw.papers === 'object') {
      Object.keys(raw.papers).forEach(function (slug) {
        const p = raw.papers[slug] || {};
        const q = freshPaper();
        q.sections = Array.isArray(p.sections) ? Array.from(new Set(p.sections.filter(Boolean))) : [];
        q.favorites = Array.isArray(p.favorites) ? Array.from(new Set(p.favorites.filter(Boolean))) : [];
        q.note = typeof p.note === 'string' ? p.note : '';
        q.quizDone = !!p.quizDone;
        q.lastViewed = Number(p.lastViewed) || 0;
        q.lastView = typeof p.lastView === 'string' ? p.lastView : 'l1';
        q.lastScroll = Number(p.lastScroll) || 0;
        out.papers[slug] = q;
      });
    }
    if (raw.terms && typeof raw.terms === 'object') {
      Object.keys(raw.terms).forEach(function (slug) {
        if (['mastered', 'learning', 'review'].includes(raw.terms[slug])) out.terms[slug] = raw.terms[slug];
      });
    }
    if (raw.routes && typeof raw.routes === 'object') {
      Object.keys(raw.routes).forEach(function (k) { if (raw.routes[k]) out.routes[k] = true; });
    }
    return out;
  }

  function loadState() {
    try {
      const raw = localStorage.getItem(STORAGE_KEY);
      return normalize(raw ? JSON.parse(raw) : null);
    } catch (err) {
      return normalize(null);
    }
  }

  let state = loadState();

  function saveState() {
    try { localStorage.setItem(STORAGE_KEY, JSON.stringify(state)); } catch (err) { /* file:// or private mode */ }
  }

  function esc(s) {
    return String(s == null ? '' : s)
      .replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;').replace(/'/g, '&#39;');
  }

  function paperState(slug) {
    if (!slug) return null;
    if (!state.papers[slug]) state.papers[slug] = freshPaper();
    const p = state.papers[slug];
    if (!Array.isArray(p.sections)) p.sections = [];
    if (!Array.isArray(p.favorites)) p.favorites = [];
    return p;
  }

  const root = (document.body && document.body.dataset.root) || '';
  window.DS = {
    STORAGE_KEY: STORAGE_KEY,
    getState: function () { return state; },
    save: saveState,
    paper: paperState,
    esc: esc,
    root: root
  };

  // ---------------------------------------------------------------- theme
  function isDark() { return document.documentElement.dataset.theme === 'dark'; }
  function setTheme(theme) {
    document.documentElement.dataset.theme = theme;
    state.theme = theme;
    saveState();
    const btn = document.getElementById('themeToggle');
    if (btn) {
      btn.textContent = theme === 'dark' ? '☀ 浅色' : '☾ 深色';
      btn.setAttribute('aria-label', theme === 'dark' ? '切换到浅色主题' : '切换到深色主题');
    }
  }
  function initTheme() {
    const explicit = state.theme;
    const prefersDark = window.matchMedia && window.matchMedia('(prefers-color-scheme: dark)').matches;
    if (!document.documentElement.dataset.theme) {
      document.documentElement.dataset.theme = explicit || (prefersDark ? 'dark' : 'light');
    }
    const btn = document.getElementById('themeToggle');
    if (btn) {
      btn.textContent = isDark() ? '☀ 浅色' : '☾ 深色';
      btn.setAttribute('aria-label', isDark() ? '切换到浅色主题' : '切换到深色主题');
      btn.addEventListener('click', function () { setTheme(isDark() ? 'light' : 'dark'); });
    }
  }

  function initSettings() {
    const fs = state.settings.fontSize || 18;
    document.documentElement.style.setProperty('--reader-font', fs + 'px');
    document.documentElement.dataset.readerWidth = state.settings.width || 'medium';
  }

  // -------------------------------------------------------------- math
  function typesetMath() {
    if (typeof window.renderMathInElement !== 'function') return;
    try {
      window.renderMathInElement(document.body, {
        delimiters: [
          { left: '$$', right: '$$', display: true },
          { left: '$', right: '$', display: false },
          { left: '\\(', right: '\\)', display: false }
        ],
        throwOnError: false,
        ignoredTags: ['script', 'noscript', 'style', 'textarea', 'pre', 'code', 'option'],
        ignoredClasses: ['no-math']
      });
    } catch (err) { /* keep reading if KaTeX fails */ }
  }

  // -------------------------------------------------------- term linking
  const SKIP_SELECTOR = 'a, button, code, pre, script, style, textarea, input, select, summary, .katex, .katex-display, .no-term, h1, h2, h3, h4, .term-popover, .breadcrumb, .site-nav, .site-header, .footer';

  function termLookup() {
    const arr = window.DS_TERMS || [];
    const bySlug = {};
    const alias = new Map();
    arr.forEach(function (t) {
      bySlug[t.slug] = t;
      [t.en, t.zh].concat(t.aliases || []).forEach(function (a) {
        if (!a) return;
        a = String(a).trim();
        if (a.length < 2) return;
        const key = a.toLowerCase();
        if (!alias.has(key)) alias.set(key, t.slug);
      });
    });
    return { bySlug: bySlug, alias: alias };
  }

  function escapeRegExp(s) { return s.replace(/[.*+?^${}()|[\]\\]/g, '\\$&'); }

  function buildTermRegex(aliasMap) {
    const parts = Array.from(aliasMap.keys())
      .sort(function (a, b) { return b.length - a.length; })
      .map(function (a) {
        let left = /^[a-zA-Z0-9]/.test(a) ? '(?<![a-zA-Z0-9_-])' : '';
        let right = /[a-zA-Z0-9]$/.test(a) ? '(?![a-zA-Z0-9_-])' : '';
        return left + escapeRegExp(a) + right;
      });
    if (!parts.length) return null;
    try { return new RegExp(parts.join('|'), 'gi'); } catch (err) { return null; }
  }

  function linkTerms() {
    const scopes = document.querySelectorAll('[data-term-scope]');
    if (!scopes.length || !(window.DS_TERMS || []).length) return;
    const look = termLookup();
    const re = buildTermRegex(look.alias);
    if (!re) return;
    const seen = {};
    const LIMIT = 3;

    scopes.forEach(function (scope) {
      const walker = document.createTreeWalker(scope, NodeFilter.SHOW_TEXT, null);
      const nodes = [];
      let n;
      while ((n = walker.nextNode())) nodes.push(n);
      nodes.forEach(function (node) {
        const parent = node.parentElement;
        if (!parent || parent.closest(SKIP_SELECTOR)) return;
        const text = node.nodeValue;
        if (!text || text.length < 2) return;
        re.lastIndex = 0;
        let m, last = 0, changed = false;
        const frag = document.createDocumentFragment();
        while ((m = re.exec(text))) {
          if (!m[0]) { re.lastIndex += 1; continue; }
          const slug = look.alias.get(m[0].toLowerCase());
          if (!slug) continue;
          seen[slug] = (seen[slug] || 0) + 1;
          if (seen[slug] > LIMIT) continue;
          if (m.index > last) frag.appendChild(document.createTextNode(text.slice(last, m.index)));
          const a = document.createElement('a');
          a.className = 'term-link';
          a.href = root + 'glossary/' + slug + '.html';
          a.dataset.term = slug;
          a.textContent = m[0];
          frag.appendChild(a);
          last = m.index + m[0].length;
          changed = true;
        }
        if (changed) {
          if (last < text.length) frag.appendChild(document.createTextNode(text.slice(last)));
          node.parentNode.replaceChild(frag, node);
        }
      });
    });
  }

  // ------------------------------------------------------- term popover
  let termPopover = null;
  let lastTermAnchor = null;

  function ensurePopover() {
    if (termPopover) return termPopover;
    const el = document.createElement('div');
    el.className = 'term-popover';
    el.id = 'termPopover';
    el.setAttribute('role', 'dialog');
    el.setAttribute('aria-label', '术语解释');
    el.hidden = true;
    el.innerHTML = '<button class="pop-close" type="button" aria-label="关闭">×</button>' +
      '<p class="pop-en"></p><h3></h3><p class="pop-one"></p><p class="pop-analogy"></p><a class="pop-link">查看完整术语卡 →</a>';
    document.body.appendChild(el);
    el.querySelector('.pop-close').addEventListener('click', closePopover);
    termPopover = el;
    return el;
  }

  function closePopover() {
    if (termPopover) termPopover.hidden = true;
    if (lastTermAnchor) lastTermAnchor.removeAttribute('aria-expanded');
    lastTermAnchor = null;
  }

  function showPopover(anchor, slug) {
    const t = (window.DS_TERMS || []).find(function (x) { return x.slug === slug; });
    if (!t) return;
    const el = ensurePopover();
    el.querySelector('.pop-en').textContent = (t.en || '') + (t.full && t.full !== t.en ? ' · ' + t.full : '');
    el.querySelector('h3').textContent = t.zh || t.en;
    el.querySelector('.pop-one').textContent = t.one || '';
    el.querySelector('.pop-analogy').textContent = t.analogy ? '类比：' + t.analogy : '';
    const link = el.querySelector('.pop-link');
    link.href = root + 'glossary/' + slug + '.html';
    link.textContent = '查看完整术语卡 →';
    el.hidden = false;
    lastTermAnchor = anchor;
    anchor.setAttribute('aria-expanded', 'true');
    const r = anchor.getBoundingClientRect();
    const scrollX = window.scrollX || window.pageXOffset || 0;
    const scrollY = window.scrollY || window.pageYOffset || 0;
    const w = el.offsetWidth, h = el.offsetHeight;
    let left = scrollX + r.left;
    left = Math.max(12, Math.min(left, scrollX + window.innerWidth - w - 12));
    let top = scrollY + r.bottom + 8;
    if (r.bottom + h + 24 > window.innerHeight) top = scrollY + r.top - h - 8;
    el.style.left = left + 'px';
    el.style.top = Math.max(scrollY + 8, top) + 'px';
  }

  document.addEventListener('click', function (e) {
    const a = e.target.closest && e.target.closest('a.term-link');
    if (a) {
      if (e.metaKey || e.ctrlKey || e.shiftKey || e.altKey || e.button === 1) return;
      e.preventDefault();
      showPopover(a, a.dataset.term);
      return;
    }
    if (termPopover && !termPopover.hidden) {
      if (!e.target.closest('.term-popover')) closePopover();
    }
  });
  document.addEventListener('keydown', function (e) { if (e.key === 'Escape') closePopover(); });
  window.addEventListener('scroll', function () { if (termPopover && !termPopover.hidden) closePopover(); }, { passive: true });

  // ----------------------------------------------------------- home filters
  function initHomeFilters() {
    const grid = document.getElementById('paperGrid');
    if (!grid) return;
    const q = document.getElementById('paperSearch');
    const cat = document.getElementById('categoryFilter');
    const diff = document.getElementById('difficultyFilter');
    const sort = document.getElementById('sortSelect');
    const count = document.getElementById('paperCount');
    const empty = document.getElementById('emptyState');
    const cards = Array.from(grid.querySelectorAll('.paper-card'));

    function apply() {
      const query = (q && q.value || '').trim().toLowerCase();
      const c = cat ? cat.value : '';
      const d = diff ? diff.value : 'all';
      let visible = 0;
      cards.forEach(function (card) {
        const hay = (card.dataset.search || '').toLowerCase();
        let ok = !query || hay.indexOf(query) !== -1;
        if (ok && c) ok = (card.dataset.cats || '').split(/\s+/).indexOf(c) !== -1;
        if (ok && d !== 'all') {
          const n = Number(card.dataset.diff);
          if (d === 'low') ok = n <= 2;
          else if (d === 'mid') ok = n === 3;
          else if (d === 'high') ok = n >= 4;
        }
        card.style.display = ok ? '' : 'none';
        if (ok) visible += 1;
      });
      const mode = sort ? sort.value : 'date-desc';
      cards.slice().sort(function (a, b) {
        if (mode === 'date-asc') return a.dataset.date.localeCompare(b.dataset.date);
        if (mode === 'diff-asc') return Number(a.dataset.diff) - Number(b.dataset.diff) || b.dataset.date.localeCompare(a.dataset.date);
        if (mode === 'diff-desc') return Number(b.dataset.diff) - Number(a.dataset.diff) || b.dataset.date.localeCompare(a.dataset.date);
        if (mode === 'title') return a.dataset.short.localeCompare(b.dataset.short);
        return b.dataset.date.localeCompare(a.dataset.date);
      }).forEach(function (card) { grid.appendChild(card); });
      if (count) count.textContent = String(visible);
      if (empty) empty.classList.toggle('show', visible === 0);
    }
    [q, cat, diff, sort].forEach(function (el) {
      if (!el) return;
      el.addEventListener(el.tagName === 'INPUT' ? 'input' : 'change', apply);
    });
    apply();
  }

  function fmtWhen(ts) {
    if (!ts) return '刚刚';
    try { return new Date(ts).toLocaleString('zh-CN', { month: 'short', day: 'numeric', hour: '2-digit', minute: '2-digit' }); }
    catch (err) { return ''; }
  }

  function paperUrl(slug, p) {
    if (slug === 'deepseek-v2') {
      let u = root + 'read/deepseek-v2.html?view=' + encodeURIComponent((p && p.lastView) || 'l1');
      if (p && p.lastScroll > 80) u += '&restore=1';
      return u;
    }
    return root + 'papers/' + slug + '.html';
  }

  function initHomeState() {
    if (document.body.dataset.page !== 'home') return;
    const papers = window.DS_PAPERS || {};
    const entries = Object.keys(state.papers)
      .map(function (slug) { return { slug: slug, p: state.papers[slug] }; })
      .filter(function (x) { return x.p.lastViewed || (x.p.sections && x.p.sections.length); })
      .sort(function (a, b) { return (b.p.lastViewed || 0) - (a.p.lastViewed || 0); });

    const mount = document.getElementById('continueMount');
    if (mount && entries.length) {
      const e = entries[0], info = papers[e.slug] || { short: e.slug };
      const total = window.DS_SAMPLE_SECTION_COUNT || 18;
      const read = e.slug === 'deepseek-v2' ? (e.p.sections || []).length : (e.p.sections || []).length;
      const pct = total ? Math.round(Math.min(100, read / total * 100)) : 0;
      mount.innerHTML = '<p class="eyebrow">继续阅读</p>' +
        '<h3>' + esc(info.short || e.slug) + ' <span class="muted small">· ' + esc(info.zh || '') + '</span></h3>' +
        '<p>' + esc(info.one || '') + '</p>' +
        '<div class="progress-line"><i style="width:' + pct + '%"></i></div>' +
        '<div class="flex-row" style="display:flex;justify-content:space-between;gap:12px;align-items:center;flex-wrap:wrap">' +
        '<span class="muted small">已读 ' + read + (e.slug === 'deepseek-v2' ? ' / ' + total : '') + ' 节 · ' + fmtWhen(e.p.lastViewed) + '</span>' +
        '<a class="btn primary" href="' + paperUrl(e.slug, e.p) + '">继续阅读 →</a></div>';
    }
    const recent = document.getElementById('recentList');
    const recentWrap = document.getElementById('recentWrap');
    if (recent && entries.length) {
      recent.innerHTML = entries.slice(0, 5).map(function (e) {
        const info = papers[e.slug] || { short: e.slug };
        return '<li><a href="' + paperUrl(e.slug, e.p) + '">' + esc(info.short) + '</a><span class="recent-time">' + fmtWhen(e.p.lastViewed) + '</span></li>';
      }).join('');
      if (recentWrap) recentWrap.hidden = false;
    }
    const started = entries.length;
    const readSec = Object.keys(state.papers).reduce(function (n, k) { return n + ((state.papers[k].sections || []).length); }, 0);
    const favs = Object.keys(state.papers).reduce(function (n, k) { return n + ((state.papers[k].favorites || []).length); }, 0);
    const setStat = function (name, v) { document.querySelectorAll('[data-home-stat="' + name + '"]').forEach(function (el) { el.textContent = String(v); }); };
    setStat('started', started); setStat('read', readSec); setStat('favorites', favs);
  }

  // --------------------------------------------------------- glossary pages
  function initGlossarySearch() {
    const input = document.getElementById('glossarySearch');
    if (!input) return;
    const cards = Array.from(document.querySelectorAll('.term-card'));
    const count = document.getElementById('glossaryCount');
    const empty = document.getElementById('glossaryEmpty');
    function apply() {
      const q = input.value.trim().toLowerCase();
      let n = 0;
      cards.forEach(function (c) {
        const ok = !q || (c.dataset.search || '').indexOf(q) !== -1;
        c.style.display = ok ? '' : 'none';
        if (ok) n++;
      });
      if (count) count.textContent = String(n);
      if (empty) empty.classList.toggle('show', n === 0);
    }
    input.addEventListener('input', apply);
    cards.forEach(function (c) {
      const slug = c.dataset.termSlug;
      const mark = c.querySelector('[data-mastery-label]');
      if (mark && state.terms[slug] === 'mastered') mark.textContent = '✓ 已掌握';
      else if (mark && state.terms[slug] === 'review') mark.textContent = '↻ 要复习';
    });
  }

  function initTermPage() {
    if (document.body.dataset.page !== 'term') return;
    const slug = document.body.dataset.slug;
    if (!slug) return;
    const btns = Array.from(document.querySelectorAll('.mastery-btn'));
    function paint() {
      btns.forEach(function (b) { b.classList.toggle('active', state.terms[slug] === b.dataset.mastery); });
    }
    btns.forEach(function (b) {
      b.addEventListener('click', function () {
        if (state.terms[slug] === b.dataset.mastery) delete state.terms[slug];
        else state.terms[slug] = b.dataset.mastery;
        saveState(); paint();
      });
    });
    paint();
  }

  function initRouteChecks() {
    if (document.body.dataset.page !== 'paths') return;
    document.querySelectorAll('input[data-route-check]').forEach(function (cb) {
      cb.checked = !!state.routes[cb.dataset.routeCheck];
      cb.addEventListener('change', function () {
        if (cb.checked) state.routes[cb.dataset.routeCheck] = true;
        else delete state.routes[cb.dataset.routeCheck];
        saveState();
      });
    });
  }

  // --------------------------------------------------------- learning centre
  function download(filename, text, mime) {
    const blob = new Blob([text], { type: mime || 'text/plain;charset=utf-8' });
    const a = document.createElement('a');
    a.href = URL.createObjectURL(blob); a.download = filename;
    document.body.appendChild(a); a.click(); a.remove();
    setTimeout(function () { URL.revokeObjectURL(a.href); }, 1000);
  }

  function markdownExport() {
    const out = [];
    out.push('# DeepSeek Papers 学习记录', '', '导出时间：' + new Date().toLocaleString('zh-CN'), '');
    out.push('## 阅读进度', '');
    const keys = Object.keys(state.papers);
    if (!keys.length) out.push('（还没有阅读记录）', '');
    keys.forEach(function (slug) {
      const p = state.papers[slug], info = (window.DS_PAPERS || {})[slug] || { short: slug };
      out.push('- ' + (info.short || slug) + '：已读 ' + (p.sections || []).length + ' 节；收藏 ' + (p.favorites || []).length + ' 段；最后阅读 ' + fmtWhen(p.lastViewed));
    });
    out.push('', '## 我的笔记', '');
    keys.forEach(function (slug) {
      if (!state.papers[slug].note) return;
      const info = (window.DS_PAPERS || {})[slug] || { short: slug };
      out.push('### ' + (info.short || slug), '', state.papers[slug].note, '');
    });
    out.push('## 收藏段落', '');
    keys.forEach(function (slug) {
      (state.papers[slug].favorites || []).forEach(function (pid) {
        const p = (window.DS_PARA_INDEX || {})[pid];
        if (p) out.push('- 【' + p.section + '】' + p.zh + '  [回到段落](' + p.url + ')');
        else out.push('- ' + pid);
      });
    });
    out.push('', '## 术语掌握', '');
    const byLabel = { mastered: '已掌握', learning: '在学', review: '要复习' };
    const termNames = {};
    (window.DS_TERMS || []).forEach(function (t) { termNames[t.slug] = t.zh + ' / ' + t.en; });
    Object.keys(state.terms).forEach(function (slug) { out.push('- ' + (termNames[slug] || slug) + '：' + (byLabel[state.terms[slug]] || state.terms[slug])); });
    if (!Object.keys(state.terms).length) out.push('（还没有标记术语）');
    out.push('', '> 这是从浏览器本地学习记录导出的 Markdown，可用于 Obsidian 等笔记工具。', '');
    return out.join('\n');
  }

  function initMe() {
    if (document.body.dataset.page !== 'me') return;
    const papers = window.DS_PAPERS || {};
    const entries = Object.keys(state.papers).map(function (slug) { return { slug: slug, p: state.papers[slug] }; });
    const readSections = entries.reduce(function (n, e) { return n + (e.p.sections || []).length; }, 0);
    const favCount = entries.reduce(function (n, e) { return n + (e.p.favorites || []).length; }, 0);
    const notes = entries.filter(function (e) { return e.p.note && e.p.note.trim(); }).length;
    const mastered = Object.keys(state.terms).filter(function (k) { return state.terms[k] === 'mastered'; }).length;
    const set = function (k, v) { document.querySelectorAll('[data-me-stat="' + k + '"]').forEach(function (el) { el.textContent = String(v); }); };
    set('started', entries.filter(function (e) { return e.p.lastViewed; }).length); set('read', readSections); set('favorites', favCount); set('notes', notes); set('mastered', mastered);

    const pbox = document.getElementById('meProgress');
    const recent = entries.filter(function (e) { return e.p.lastViewed; }).sort(function (a, b) { return b.p.lastViewed - a.p.lastViewed; });
    if (pbox) {
      if (!recent.length) pbox.innerHTML = '<p class="empty">还没有阅读记录。去 <a href="' + root + 'read/deepseek-v2.html">DeepSeek-V2 精读工作台</a> 开始第一周。</p>';
      else pbox.innerHTML = recent.map(function (e) {
        const info = papers[e.slug] || { short: e.slug };
        const total = e.slug === 'deepseek-v2' ? (window.DS_SAMPLE_SECTION_COUNT || 18) : 0;
        const pct = total ? Math.round(Math.min(100, (e.p.sections || []).length / total * 100)) : 0;
        return '<div class="dash-paper"><div><a class="dp-title" href="' + paperUrl(e.slug, e.p) + '">' + esc(info.short || e.slug) + '</a>' +
          '<div class="dp-meta">' + fmtWhen(e.p.lastViewed) + (total ? ' · ' + (e.p.sections || []).length + '/' + total + ' 节' : '') + '</div></div>' +
          '<div class="dp-progress"><div class="dp-bar"><i style="width:' + pct + '%"></i></div></div>' +
          '<div><a class="small text-link" href="' + paperUrl(e.slug, e.p) + '">继续 →</a></div></div>';
      }).join('');
    }

    const fbox = document.getElementById('meFavorites');
    const allFavs = [];
    entries.forEach(function (e) { (e.p.favorites || []).forEach(function (id) { allFavs.push({ slug: e.slug, id: id }); }); });
    if (fbox) {
      if (!allFavs.length) fbox.innerHTML = '<p class="empty">还没有收藏段落。在双语对照里点“☆ 收藏”，就能把它留在这里。</p>';
      else fbox.innerHTML = allFavs.map(function (f) {
        const pi = (window.DS_PARA_INDEX || {})[f.id] || { section: '', zh: f.id, url: '' };
        return '<div class="fav-item">' + esc(pi.zh) + '<span class="fav-src">' + esc(pi.section) + (pi.url ? ' · <a href="' + root + pi.url + '">回到段落</a>' : '') + '</span></div>';
      }).join('');
    }

    const nbox = document.getElementById('meNotes');
    if (nbox) {
      const withNotes = entries.filter(function (e) { return e.p.note && e.p.note.trim(); });
      if (!withNotes.length) nbox.innerHTML = '<p class="empty">还没有笔记。读完一篇，在精读页底部写几句就够了。</p>';
      else nbox.innerHTML = withNotes.map(function (e) {
        const info = papers[e.slug] || { short: e.slug };
        return '<div class="fav-item"><strong>' + esc(info.short || e.slug) + '</strong><br>' + esc(e.p.note).replace(/\n/g, '<br>') +
          '<span class="fav-src"><a href="' + paperUrl(e.slug, e.p) + '">继续编辑 →</a></span></div>';
      }).join('');
    }

    const tbox = document.getElementById('meTerms');
    if (tbox) {
      const ts = window.DS_TERMS || [];
      const map = {}; ts.forEach(function (t) { map[t.slug] = t; });
      const labeled = Object.keys(state.terms);
      if (!labeled.length) tbox.innerHTML = '<p class="empty">还没有标记术语。在<a href="' + root + 'glossary.html">术语词典</a>里可以标“已掌握 / 在学 / 要复习”。</p>';
      else tbox.innerHTML = '<div class="related-links">' + labeled.map(function (s) {
        const t = map[s] || { zh: s, en: '' };
        return '<a class="tag" href="' + root + 'glossary/' + s + '.html">' + esc(t.zh || s) + ' · ' + ({ mastered: '已掌握', learning: '在学', review: '要复习' }[state.terms[s]] || '') + '</a>';
      }).join('') + '</div>';
    }

    const exportBtn = document.getElementById('exportJson');
    if (exportBtn) exportBtn.addEventListener('click', function () {
      download('deepseek-papers-progress-' + new Date().toISOString().slice(0, 10) + '.json', JSON.stringify(state, null, 2), 'application/json;charset=utf-8');
    });
    const mdBtn = document.getElementById('exportMarkdown');
    if (mdBtn) mdBtn.addEventListener('click', function () {
      download('deepseek-papers-notes-' + new Date().toISOString().slice(0, 10) + '.md', markdownExport(), 'text/markdown;charset=utf-8');
    });
    const importBtn = document.getElementById('importJson');
    const importFile = document.getElementById('importFile');
    if (importBtn && importFile) {
      importBtn.addEventListener('click', function () { importFile.click(); });
      importFile.addEventListener('change', function () {
        const file = importFile.files && importFile.files[0];
        if (!file) return;
        const r = new FileReader();
        r.onload = function () {
          try {
            const parsed = JSON.parse(String(r.result));
            if (!parsed || typeof parsed !== 'object' || !parsed.papers) throw new Error('bad file');
            state = normalize(parsed);
            saveState();
            window.location.reload();
          } catch (err) { alert('导入失败：请选择本页导出的 JSON 学习记录。'); }
          importFile.value = '';
        };
        r.readAsText(file);
      });
    }
    const reset = document.getElementById('resetState');
    if (reset) reset.addEventListener('click', function () {
      if (!confirm('确定清空全部学习记录吗？建议先导出 JSON 或 Markdown 笔记。')) return;
      state = normalize(null); saveState(); window.location.reload();
    });
  }

  // --------------------------------------------------------------- init
  initTheme();
  initSettings();
  initHomeFilters();
  initHomeState();
  initGlossarySearch();
  initTermPage();
  initRouteChecks();
  initMe();

  typesetMath();
  linkTerms();

  // Make external links safe & open in a new tab.
  document.querySelectorAll('main a[href^="http"]').forEach(function (a) {
    if (!a.closest('.katex')) {
      a.target = '_blank';
      a.rel = 'noopener noreferrer';
    }
  });
})();
