/* Прямые ссылки карты Нейросоюза. Подключается до общей читалки Meat Map и не меняет её код. */
(() => {
  'use strict';
  const site = 'https://meatmap.neurosouz.com/';
  // Прежние адреса веток и маршрутов. В общей читалке это topic и question.
  const kinds = {branch:'topic', path:'question'};
  function translate() {
    const old = /^#(branch|path)\/([a-z0-9][a-z0-9-]*)\/?$/.exec(location.hash);
    if (old) history.replaceState(history.state, '', '#' + kinds[old[1]] + '/' + old[2] + '/');
  }
  translate();
  addEventListener('hashchange', translate);

  const text = {
    article: ['Скопировать ссылку на статью', 'Ссылка на статью скопирована'],
    branch: ['Скопировать ссылку на ветку', 'Ссылка на ветку скопирована'],
    path: ['Скопировать ссылку на маршрут', 'Ссылка на маршрут скопирована'],
  };
  const places = [
    ['.articleHead', 'article', () => document.querySelector('#mm-right article[data-selected]')?.dataset.selected],
    ['.sheetBar', 'article', () => document.querySelector('.articleSheet article[data-selected]')?.dataset.selected],
    ['.questionBar', 'path', () => document.querySelector('.questionBar')?.dataset.pathActive],
    ['.levelTrail', 'branch', () => document.querySelector('[data-crumb][aria-current]')?.dataset.crumb.replace(/^group:/, '')],
  ];
  const valid = id => typeof id === 'string' && /^[a-z0-9][a-z0-9-]*$/.test(id);

  let notice, timeout;
  function say(words) {
    if (!notice) {
      notice = document.createElement('div');
      notice.className = 'ns-notice ns-toast';
      notice.setAttribute('role', 'status');
      document.body.append(notice);
    }
    notice.textContent = words;
    clearTimeout(timeout);
    timeout = setTimeout(() => { notice.textContent = ''; }, 2300);
  }
  function manualCopy(url, trigger) {
    if (document.querySelector('.ns-copy')) return;
    const dialog = document.createElement('dialog');
    dialog.className = 'ns-copy';
    dialog.setAttribute('aria-labelledby', 'ns-copy-title');
    dialog.innerHTML = '<header><b id="ns-copy-title">Скопируй ссылку</b><button type="button" aria-label="Закрыть">×</button></header>' +
      '<p>Браузер не разрешил автоматическое копирование. Скопируй выделенный адрес вручную.</p>' +
      '<input type="text" aria-label="Прямая ссылка" readonly><a target="_top">Открыть по ссылке ↗</a>';
    const field = dialog.querySelector('input');
    field.value = url;
    dialog.querySelector('a').href = url;
    dialog.querySelector('button').onclick = () => dialog.close();
    dialog.onclose = () => {
      dialog.remove();
      if (trigger.isConnected) trigger.focus({preventScroll: true});
    };
    document.body.append(dialog);
    dialog.showModal();
    field.onclick = () => field.select();
    field.focus({preventScroll: true});
    field.select();
  }
  function button(kind, find) {
    const b = document.createElement('button');
    b.type = 'button';
    b.className = 'ns-link';
    b.dataset.linkKind = kind;
    b.title = text[kind][0];
    b.setAttribute('aria-label', text[kind][0]);
    b.innerHTML = '<svg viewBox="0 0 24 24" width="19" height="19" fill="none" stroke="currentColor" stroke-width="1.85" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">' +
      '<path d="M10 13a5 5 0 0 0 7.5.5l3-3a5 5 0 1 0-7-7L12 5M14 11a5 5 0 0 0-7.5-.5l-3 3a5 5 0 0 0 7 7L12 19M9.5 14.5l5-5"/></svg>';
    b.onclick = async () => {
      const id = find();
      if (!valid(id)) return;
      const url = site + kind + '/' + id + '/';
      try {
        await navigator.clipboard.writeText(url);
        say(text[kind][1]);
      } catch { manualCopy(url, b); }
    };
    return b;
  }
  function place() {
    for (const [where, kind, find] of places) {
      const bar = document.querySelector(where);
      if (!bar) continue;
      let b = bar.querySelector(':scope > .ns-link');
      if (!b) bar.append(b = button(kind, find));
      const off = !valid(find());
      if (b.hidden !== off) b.hidden = off;
    }
  }
  let queued = false;
  function refresh() {
    if (queued) return;
    queued = true;
    requestAnimationFrame(() => { queued = false; place(); });
  }
  addEventListener('DOMContentLoaded', () => {
    new MutationObserver(refresh).observe(document.body, {subtree: true, childList: true, attributes: true,
      attributeFilter: ['data-selected', 'data-crumb', 'aria-current', 'data-path-active']});
    refresh();
  });
})();
