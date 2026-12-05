import { LEETCODE } from './constants.js';

// Returns the submission id if (url, json) is an accepted real Submit, else null.
export function acceptedSubmissionId(url, json) {
  const m = LEETCODE.checkUrl.exec(url || '');
  if (!m || !/^\d+$/.test(m[1]) || !json) return null;
  if (json.state !== 'SUCCESS') return null;
  if (json.status_msg !== 'Accepted' || json.status_code !== 10) return null;
  return m[1];
}

export function createLeetcodeDetector({ onAccepted, getSlug, getMeta = async () => null, storage }) {
  const seen = new Set();
  return async function onResponse(url, json) {
    const id = acceptedSubmissionId(url, json);
    if (!id) return;
    const key = `sent:leetcode:${id}`;
    if (seen.has(id) || storage.get(key, false)) return;
    seen.add(id); storage.set(key, true);
    const siteSlug = getSlug();
    if (!siteSlug) return;
    let meta = null;
    try { meta = await getMeta(siteSlug); } catch (e) { /* metadata is only a fallback */ }
    onAccepted({ site: 'leetcode', siteSlug, submissionId: id, lang: json.lang || json.pretty_lang || null, siteMeta: meta || {}, extra: {} });
  };
}
