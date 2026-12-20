/* DeepSeek-V2 reading workbench: view modes, progress, notes, favourites. */
(function () {
  'use strict';
  if (document.body.dataset.page !== 'reader') return;

  const DS = window.DS;
  const state = DS.getState();
  const slug = document.body.dataset.slug || 'deepseek-v2';
  const p = DS.paper(slug);
  const views = Array.from(document.querySelectorAll('.view'));
  const viewIds = views.map(function (v) { return v.id; });
  const tabs = Array.from(document.querySelectorAll('.mode-tab[data-view]'));
  const sections = Array.from(document.querySelectorAll('.bilingual-section'));
  const total = sections.length || 1;
  const qs = new URLSearchParams(location.search);
  let currentView = 'l1';
  let noteTimer = null;
  let saveTimer = null;

  function save() { DS.save(); }

  function updateProgressUI() {
    const read = sections.filter(function (s) { return p.sections.includes(s.dataset.section); }).length;
    const text = document.getElementById('readerProgressText');
    const fill = document.getElementById('readerProgressBar');
    if (text) text.textContent = '已读 ' + read + ' / ' + total + ' 节' + (p.quizDone ? ' · 自测已完成' : '');
    if (fill) fill.style.width = Math.round(read / total * 100) + '%';

    document.querySelectorAll('[data-section-mark]').forEach(function (btn) {
      const done = p.sections.includes(btn.dataset.sectionMark);
      btn.classList.toggle('done', done);
      btn.setAttribute('aria-pressed', done ? 'true' : 'false');
      btn.textContent = done ? '✓ 已读' : '标记本节已读';
    });
    document.querySelectorAll('[data-toc-mark]').forEach(function (el) {
      el.textContent = p.sections.includes(el.dataset.tocMark) ? '✓' : '';
    });
  }

  function setView(view, opts) {
    opts = opts || {};
    if (!viewIds.includes(view)) view = 'l1';
    currentView = view;
    views.forEach(function (v) { v.classList.toggle('active', v.id === view); });
    tabs.forEach(function (t) {
      const active = t.dataset.view === view;
      t.classList.toggle('active', active);
      t.setAttribute('aria-selected', active ? 'true' : 'false');
    });
    p.lastView = view;
    save();
    if (opts.updateURL !== false) {
      try {
        const url = new URL(location.href);
        url.searchParams.set('view', view);
        url.hash = '';
        history.replaceState(null, '', url.pathname + url.search);
      } catch (err) { /* file:// in some browsers */ }
    }
    if (opts.top !== false) {
      const hero = document.querySelector('.reader-hero');
      if (hero) hero.scrollIntoView({ block: 'start' });
    }
  }

  function initialiseView() {
    let initial = qs.get('view') || p.lastView || 'l1';
    const initialHash = location.hash;
    if (initialHash) {
      const target = document.getElementById(initialHash.slice(1));
      const owner = target && target.closest('.view');
      if (owner) initial = owner.id;
    }
    setView(initial, { top: false, updateURL: !initialHash });
    if (initialHash) {
      const target = document.getElementById(initialHash.slice(1));
      if (target) setTimeout(function () { target.scrollIntoView({ block: 'start' }); }, 80);
    } else if (qs.get('restore') === '1' && p.lastScroll > 80) {
      setTimeout(function () { window.scrollTo(0, p.lastScroll); }, 100);
    }
  }

  tabs.forEach(function (tab) {
    tab.addEventListener('click', function () { setView(tab.dataset.view); });
  });

  // Allow links inside the prose / TOC to jump into another reading view.
  document.addEventListener('click', function (e) {
    const a = e.target.closest && e.target.closest('a[href^="#"]');
    if (!a) return;
    const id = decodeURIComponent(a.getAttribute('href').slice(1));
    if (!id) return;
    const target = document.getElementById(id);
    if (!target) return;
    const owner = target.closest('.view');
    if (!owner) return;
    e.preventDefault();
    setView(owner.id, { top: false, updateURL: false });
    history.replaceState(null, '', '#' + id);
    target.scrollIntoView({ behavior: 'smooth', block: 'start' });
  });

  window.addEventListener('hashchange', function () {
    if (!location.hash) return;
    const target = document.getElementById(location.hash.slice(1));
    const owner = target && target.closest('.view');
    if (!owner) return;
    setView(owner.id, { top: false, updateURL: false });
    if (target) target.scrollIntoView({ block: 'start' });
  });

  // Reading progress: mark / unmark sections.
  document.querySelectorAll('[data-section-mark]').forEach(function (btn) {
    btn.addEventListener('click', function () {
      const id = btn.dataset.sectionMark;
      const i = p.sections.indexOf(id);
      if (i === -1) p.sections.push(id); else p.sections.splice(i, 1);
      save();
      updateProgressUI();
    });
  });

  // Favourite a paragraph.
  document.querySelectorAll('[data-fav-toggle]').forEach(function (btn) {
    const initialOn = p.favorites.includes(btn.dataset.favToggle);
    btn.setAttribute('aria-pressed', initialOn ? 'true' : 'false');
    btn.textContent = initialOn ? '★ 已收藏' : '☆ 收藏';
    const initialPair = btn.closest('.pair');
    if (initialPair) initialPair.classList.toggle('is-fav', initialOn);
    btn.addEventListener('click', function () {
      const id = btn.dataset.favToggle;
      const i = p.favorites.indexOf(id);
      if (i === -1) p.favorites.push(id); else p.favorites.splice(i, 1);
      const on = p.favorites.includes(id);
      btn.setAttribute('aria-pressed', on ? 'true' : 'false');
      btn.textContent = on ? '★ 已收藏' : '☆ 收藏';
      const pair = btn.closest('.pair');
      if (pair) pair.classList.toggle('is-fav', on);
      save();
    });
  });

  // Note editor.
  const note = document.getElementById('paperNote');
  const noteSaved = document.getElementById('noteSaved');
  if (note) {
    note.value = p.note || '';
    note.addEventListener('input', function () {
      p.note = note.value;
      if (noteSaved) noteSaved.textContent = '正在保存…';
      clearTimeout(noteTimer);
      noteTimer = setTimeout(function () {
        save();
        if (noteSaved) noteSaved.textContent = '已保存（仅保存在此浏览器） · ' + new Date().toLocaleTimeString('zh-CN', { hour: '2-digit', minute: '2-digit' });
      }, 350);
    });
  }

  // Quiz completion.
  const quizDone = document.getElementById('quizDone');
  if (quizDone) {
    quizDone.checked = !!p.quizDone;
    quizDone.addEventListener('change', function () {
      p.quizDone = quizDone.checked;
      save(); updateProgressUI();
    });
  }

  // Font size and reader width are shared preferences.
  const settings = state.settings;
  function paintPreferences() {
    document.documentElement.style.setProperty('--reader-font', settings.fontSize + 'px');
    document.documentElement.dataset.readerWidth = settings.width;
    const fontVal = document.getElementById('fontValue');
    if (fontVal) fontVal.textContent = String(settings.fontSize);
    document.querySelectorAll('[data-width]').forEach(function (b) {
      b.classList.toggle('active', b.dataset.width === settings.width);
      b.setAttribute('aria-pressed', b.dataset.width === settings.width ? 'true' : 'false');
    });
  }
  document.querySelectorAll('[data-font-step]').forEach(function (btn) {
    btn.addEventListener('click', function () {
      settings.fontSize = Math.min(24, Math.max(15, (settings.fontSize || 18) + Number(btn.dataset.fontStep)));
      save(); paintPreferences();
    });
  });
  document.querySelectorAll('[data-width]').forEach(function (btn) {
    btn.addEventListener('click', function () {
      settings.width = btn.dataset.width;
      save(); paintPreferences();
    });
  });

  // Remember scroll position (debounced) so “继续阅读” can come back.
  window.addEventListener('scroll', function () {
    clearTimeout(saveTimer);
    saveTimer = setTimeout(function () {
      p.lastScroll = window.scrollY;
      p.lastViewed = Date.now();
      save();
    }, 600);
  }, { passive: true });

  p.lastViewed = Date.now();
  save();

  initialiseView();
  updateProgressUI();
  paintPreferences();
})();
