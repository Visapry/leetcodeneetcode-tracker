import { describe, it, expect } from 'vitest';
import { readdirSync, readFileSync } from 'node:fs';
import { createNeetcodeDetector } from '../src/detect-neetcode.js';

const dir = new URL('./fixtures/neetcode/', import.meta.url);
const fx = readdirSync(dir).filter((f) => f.endsWith('.json')).sort().map((f) => ({ f, ...JSON.parse(readFileSync(new URL(f, dir), 'utf8')) }));
const store = () => { const m = new Map(); return { get: (k, d) => (m.has(k) ? m.get(k) : d), set: (k, v) => m.set(k, v) }; };

function setup() {
  const events = []; let timer = null;
  const d = createNeetcodeDetector({ onAccepted: (e) => events.push(e), storage: store(),
    setTimer: (fn) => { timer = fn; return 1; }, clearTimer: () => { timer = null; } });
  return { d, events, fire: () => timer && timer() };
}
const by = (p) => fx.filter((x) => x.f.includes(p));
const feed = (d, x) => d(x.url, x.request, x.response);

describe('neetcode detection (HAR fixtures)', () => {
  it('fixtures are sanitised', () => {
    for (const x of fx) expect(JSON.stringify(x)).not.toMatch(/"rawCode": "(?!<redacted code>)/);
  });
  it('10 runCode calls give no events, including the Accepted ones', () => {
    const { d, events, fire } = setup();
    const runs = by('runCode');
    expect(runs).toHaveLength(10);
    runs.forEach((x) => feed(d, x)); fire();
    expect(events).toHaveLength(0);
  });
  it('executeCode Submit gives exactly one event with token and lang', () => {
    const { d, events, fire } = setup();
    const [sub] = by('executeCode');
    feed(d, by('getProblemMetadata')[0]);
    feed(d, sub); fire();
    expect(events).toHaveLength(1);
    expect(events[0]).toMatchObject({ site: 'neetcode', siteSlug: 'duplicate-integer', submissionId: sub.response.data.token, lang: 'java' });
    expect(events[0].siteMeta).toEqual({ title: 'Contains Duplicate', difficulty: 'Easy' });
  });
  it('attempt session within 5s adds wall_seconds and extras', () => {
    const { d, events } = setup();
    feed(d, by('executeCode')[0]);
    expect(events).toHaveLength(0);
    feed(d, by('callable')[0]);
    expect(events).toHaveLength(1);
    const s = by('callable')[0].request.data;
    expect(events[0].extra).toEqual({ wallSeconds: Math.round(s.timeSpentMs / 1000), attemptCount: s.attemptCount,
      soloSolve: s.soloSolve, usedHints: s.usedHints, openedSolutions: s.openedSolutions });
  });
  it('late or missing session still sends the solve', () => {
    const { d, events, fire } = setup();
    feed(d, by('executeCode')[0]); fire();
    expect(events).toHaveLength(1);
    expect(events[0].extra).toEqual({});
    feed(d, by('callable')[0]);
    expect(events).toHaveLength(1);
  });
  it('a repeated executeCode reply with the same token is sent once', () => {
    const { d, events, fire } = setup();
    feed(d, by('executeCode')[0]); feed(d, by('executeCode')[0]); fire();
    expect(events).toHaveLength(1);
  });
  it('a Submit that is not fully correct gives none', () => {
    const { d, events, fire } = setup();
    const x = structuredClone(by('executeCode')[0]);
    x.response.data.correct_test_case_count = 3; x.response.data.status = { id: 4, description: 'Wrong Answer' };
    feed(d, x); fire();
    expect(events).toHaveLength(0);
  });
  it('works with a relative URL', () => {
    const { d, events, fire } = setup();
    const x = structuredClone(by('executeCode')[0]);
    x.url = '/api/executeCodeFunctionHttp';
    feed(d, x); fire();
    expect(events).toHaveLength(1);
  });
  it('a runCode URL never counts even with a Submit-shaped reply', () => {
    const { d, events, fire } = setup();
    const x = structuredClone(by('executeCode')[0]);
    x.url = x.url.replace('executeCode', 'runCode');
    feed(d, x); fire();
    expect(events).toHaveLength(0);
  });
});
