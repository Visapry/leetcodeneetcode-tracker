import { describe, it, expect } from 'vitest';
import { readFileSync } from 'node:fs';
import { createLeetcodeDetector } from '../src/detect-leetcode.js';
const fx = JSON.parse(readFileSync(new URL('./fixtures/leetcode/submit-check.json', import.meta.url), 'utf8'));

const store = () => { const m = new Map(); return { get: (k, d) => (m.has(k) ? m.get(k) : d), set: (k, v) => m.set(k, v) }; };
const ok = { state: 'SUCCESS', status_msg: 'Accepted', status_code: 10, lang: 'python3' };

function setup() {
  const events = [];
  const d = createLeetcodeDetector({ onAccepted: (e) => events.push(e), getSlug: () => 'two-sum', storage: store(),
    getMeta: async () => ({ number: 1, title: 'Two Sum', difficulty: 'Easy' }) });
  return { d, events };
}
const url = (id) => `https://leetcode.com/submissions/detail/${id}/check/`;

describe('leetcode detection', () => {
  it('accepted numeric id gives one event, repeated polls give none', async () => {
    const { d, events } = setup();
    await d(url('12345'), ok); await d(url('12345'), ok); await d(url('12345'), ok);
    expect(events).toHaveLength(1);
    expect(events[0]).toMatchObject({ site: 'leetcode', siteSlug: 'two-sum', submissionId: '12345', lang: 'python3' });
    expect(events[0].siteMeta.number).toBe(1);
  });
  it('real captured Submit (v2 check URL): PENDING polls give none, the final reply gives one event', async () => {
    const { d, events } = setup();
    for (const x of fx) await d(x.url, x.response);
    for (const x of fx) await d(x.url, x.response);
    expect(events).toHaveLength(1);
    expect(events[0].submissionId).toBe(fx.at(-1).response.submission_id);
    expect(events[0].lang).toBe('java');
  });
  it.each([
    ['runcode id', url('runcode_abc'), ok],
    ['wrong answer', url('1'), { state: 'SUCCESS', status_msg: 'Wrong Answer', status_code: 11 }],
    ['pending', url('2'), { state: 'PENDING' }],
    ['started', url('3'), { state: 'STARTED' }],
    ['other url', 'https://leetcode.com/graphql', ok],
  ])('%s gives none', async (_n, u, body) => {
    const { d, events } = setup();
    await d(u, body);
    expect(events).toHaveLength(0);
  });
});
