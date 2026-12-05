import { NEETCODE } from './constants.js';

function fnName(url) {
  // absolute or relative URL: .../api/<name>FunctionHttp
  const m = /\/api\/([A-Za-z]+FunctionHttp)(?:[?#]|$)/.exec(String(url || ''));
  return m ? m[1] : null;
}

// Handles NeetCode API responses. Scheduler is injectable for tests.
export function createNeetcodeDetector({ onAccepted, storage, setTimer = setTimeout, clearTimer = clearTimeout }) {
  const metaBySlug = {};
  const sentTokens = new Set();
  let pending = null; // { event, timer }

  function emit() {
    if (!pending) return;
    clearTimer(pending.timer);
    const ev = pending.event; pending = null;
    onAccepted(ev);
  }

  return function onResponse(url, req, res) {
    const fn = fnName(url);
    const reqData = (req && req.data) || {};
    const data = res && res.data;
    if (fn === NEETCODE.metadataFn) {
      if (data && data.id) metaBySlug[data.id] = { title: data.name, difficulty: data.difficulty };
      return;
    }
    if (fn === NEETCODE.runFn) return; // Run is never a solve, even if every entry says Accepted
    if (fn === NEETCODE.submitFn) {
      if (!data || Array.isArray(data) || !data.status) return;
      if (data.status.id !== NEETCODE.acceptedStatusId || data.correct_test_case_count !== data.test_case_count) return;
      const token = data.token;
      if (!token || sentTokens.has(token) || storage.get(`sent:neetcode:${token}`, false)) return;
      sentTokens.add(token); storage.set(`sent:neetcode:${token}`, true);
      emit(); // flush any previous pending event without session data
      const siteSlug = reqData.problemId;
      pending = {
        event: { site: 'neetcode', siteSlug, submissionId: token, lang: reqData.lang || null,
                 siteMeta: metaBySlug[siteSlug] || {}, extra: {} },
        timer: setTimer(emit, NEETCODE.sessionWaitMs),
      };
      return;
    }
    if (fn === NEETCODE.callableFn && reqData.functionId === NEETCODE.sessionFunctionId) {
      if (pending && pending.event.siteSlug === reqData.problemId) {
        const ev = pending.event;
        if (typeof reqData.timeSpentMs === 'number') ev.extra.wallSeconds = Math.round(reqData.timeSpentMs / 1000);
        for (const k of ['attemptCount', 'soloSolve', 'usedHints', 'openedSolutions']) {
          if (reqData[k] !== undefined) ev.extra[k] = reqData[k];
        }
        emit();
      }
    }
  };
}
