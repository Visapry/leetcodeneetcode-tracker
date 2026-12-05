/* global GM_getValue, GM_setValue, GM_xmlhttpRequest, GM_registerMenuCommand, unsafeWindow */
import { DEFAULT_BACKEND, FLUSH_MS, LEETCODE } from './constants.js';
import { Timer, problemFromUrl } from './timer.js';
import { createSender } from './client.js';
import { createLeetcodeDetector } from './detect-leetcode.js';
import { createNeetcodeDetector } from './detect-neetcode.js';
import { hookFetch, hookXhr } from './hooks.js';

const site = location.hostname === 'leetcode.com' ? 'leetcode' : 'neetcode';
const win = typeof unsafeWindow !== 'undefined' ? unsafeWindow : window;
const storage = { get: (k, d) => GM_getValue(k, d), set: (k, v) => GM_setValue(k, v) };
const tabId = Math.random().toString(36).slice(2);
const log = (...a) => console.log('[lc-tracker]', ...a);
log('loaded on', location.href, '| backend', GM_getValue('backendUrl', DEFAULT_BACKEND), '| api key set:', !!GM_getValue('apiKey', ''));

// ---- toast ---------------------------------------------------------------
function toast(text, error = false) {
  const show = () => {
    const el = document.createElement('div');
    el.textContent = text;
    el.style.cssText = `position:fixed;right:16px;bottom:16px;z-index:2147483647;padding:10px 14px;border-radius:6px;font:13px sans-serif;color:#fff;background:${error ? '#b3261e' : '#1b6e3c'};box-shadow:0 2px 8px #0006`;
    document.documentElement.appendChild(el);
    setTimeout(() => el.remove(), 5000);
  };
  if (document.documentElement) show(); else document.addEventListener('DOMContentLoaded', show);
}

// ---- config --------------------------------------------------------------
GM_registerMenuCommand('Set backend URL', () => {
  const v = prompt('Backend URL', GM_getValue('backendUrl', DEFAULT_BACKEND));
  if (v) GM_setValue('backendUrl', v.replace(/\/+$/, ''));
});
GM_registerMenuCommand('Set API key', () => {
  const v = prompt('API key', GM_getValue('apiKey', ''));
  if (v !== null) GM_setValue('apiKey', v);
});

// ---- sender --------------------------------------------------------------
function post(payload) {
  log('POST', payload);
  return new Promise((resolve) => {
    GM_xmlhttpRequest({
      method: 'POST', url: `${GM_getValue('backendUrl', DEFAULT_BACKEND)}/api/solves`,
      headers: { 'Content-Type': 'application/json', 'X-API-Key': GM_getValue('apiKey', '') },
      data: JSON.stringify(payload), timeout: 10000,
      onload: (r) => { log('response', r.status, r.responseText); resolve({ status: r.status, body: r.responseText, error: `HTTP ${r.status} ${r.responseText}`.slice(0, 200) }); },
      onerror: (e) => { log('network error', e); resolve({ status: 0, error: 'backend unreachable (check @connect permission prompt, URL)' }); },
      ontimeout: () => resolve({ status: 0, error: 'backend timeout' }),
    });
  });
}
const sender = createSender({
  post, storage,
  onResult: (p, r) => {
    const label = p.__label || p.site_slug;
    if (r.ok) toast(`Logged ${label}, ${p.__time}`);
    else toast(r.retry ? `Could not log ${label} (${r.error}); will retry` : `Rejected ${label}: ${r.error}`, true);
  },
});

// ---- timer ---------------------------------------------------------------
const timer = new Timer({ clock: Date.now, storage, tabId, visible: document.visibilityState === 'visible' });
const current = () => problemFromUrl(site, location.pathname);
let lastKey = null;
function syncProblem() {
  const p = current(); const k = p && `${p.site}:${p.slug}`;
  if (k !== lastKey) { lastKey = k; timer.setProblem(p); }
}
document.addEventListener('visibilitychange', () => { syncProblem(); timer.setVisible(document.visibilityState === 'visible'); });
addEventListener('pagehide', () => { timer.tick(); timer.flush(); });
addEventListener('popstate', syncProblem);
for (const m of ['pushState', 'replaceState']) {
  const o = history[m];
  history[m] = function () { const r = o.apply(this, arguments); syncProblem(); return r; };
}
setInterval(() => { syncProblem(); timer.tick(); timer.flush(); }, 1000);
setInterval(() => sender.flushQueue(), 60000);
syncProblem();
sender.flushQueue();

// ---- accepted ------------------------------------------------------------
function fmt(ms) { const s = Math.round(ms / 1000); return `${Math.floor(s / 60)}m ${String(s % 60).padStart(2, '0')}s`; }

function onAccepted(ev) {
  log('accepted detected', ev);
  const rec = timer.take({ site: ev.site, slug: ev.siteSlug });
  const m = ev.siteMeta || {};
  const payload = {
    site: ev.site, submission_id: String(ev.submissionId), site_slug: ev.siteSlug, lang: ev.lang,
    started_at: rec.firstSeenAt, solved_at: new Date().toISOString(), active_seconds: Math.round(rec.activeMs / 1000),
    title: m.title, difficulty: m.difficulty, problem_number: m.number,
    wall_seconds: ev.extra.wallSeconds, attempt_count: ev.extra.attemptCount, solo_solve: ev.extra.soloSolve,
    used_hints: ev.extra.usedHints, opened_solutions: ev.extra.openedSolutions,
  };
  for (const k of Object.keys(payload)) if (payload[k] === undefined || payload[k] === null) delete payload[k];
  const label = (m.number ? `#${m.number} ` : '') + (m.title || ev.siteSlug);
  Object.defineProperty(payload, '__label', { value: label, enumerable: false });
  Object.defineProperty(payload, '__time', { value: `${m.difficulty ? `(${m.difficulty}), ` : ''}${fmt(rec.activeMs)}`, enumerable: false });
  sender.send(payload);
}

// ---- site hooks ----------------------------------------------------------
if (site === 'leetcode') {
  const metaCache = {};
  const getMeta = async (slug) => {
    if (metaCache[slug]) return metaCache[slug];
    const csrf = (document.cookie.match(/(?:^|; )csrftoken=([^;]+)/) || [])[1] || '';
    const r = await fetch(LEETCODE.graphql, {
      method: 'POST', credentials: 'same-origin',
      headers: { 'Content-Type': 'application/json', 'x-csrftoken': csrf },
      body: JSON.stringify({ query: LEETCODE.metaQuery, variables: { s: slug } }),
    });
    const q = (await r.json()).data.question;
    return (metaCache[slug] = { number: Number(q.questionFrontendId), title: q.title, difficulty: q.difficulty });
  };
  const detect = createLeetcodeDetector({ onAccepted, storage, getMeta, getSlug: () => (current() || {}).slug });
  hookFetch(win, (url, json) => detect(url, json));
  hookXhr(win, (url, req, res) => { if (/\/check\//.test(url)) log('leetcode check', url, res && res.status_msg); detect(url, res); });
} else {
  const detect = createNeetcodeDetector({ onAccepted, storage });
  hookXhr(win, (url, req, res) => { if (/FunctionHttp/.test(url)) log('neetcode api', url, /executeCode/.test(url) ? { status: res && res.data && res.data.status, correct: res && res.data && res.data.correct_test_case_count, total: res && res.data && res.data.test_case_count, token: res && res.data && !!res.data.token } : ''); detect(url, req, res); });
}
