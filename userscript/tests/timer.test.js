import { describe, it, expect } from 'vitest';
import { Timer, problemFromUrl } from '../src/timer.js';

const mkStorage = (m = new Map()) => ({ get: (k, d) => (m.has(k) ? m.get(k) : d), set: (k, v) => m.set(k, v), m });
const P = { site: 'leetcode', slug: 'two-sum' };
function mk(now, storage, tab = 'a') {
  const t = new Timer({ clock: () => now.v, storage, tabId: tab });
  return t;
}

describe('timer', () => {
  it('counts only while visible; ignores focus', () => {
    const now = { v: 0 }, s = mkStorage(), t = mk(now, s);
    t.setProblem(P);
    now.v += 60000; t.tick(); // visible but window may be unfocused: still counts
    t.setVisible(false);
    now.v += 120000; t.tick();
    t.setVisible(true);
    now.v += 30000;
    expect(t.read(P).activeMs).toBe(90000);
  });
  it('does not count off a problem page', () => {
    const now = { v: 0 }, t = mk(now, mkStorage());
    t.setProblem(null); now.v += 5000; t.tick();
    t.setProblem(P);
    expect(t.read(P).activeMs).toBe(0);
  });
  it('persists across a simulated reload', () => {
    const now = { v: 0 }, s = mkStorage(), t = mk(now, s);
    t.setProblem(P); now.v += 40000; t.tick(); t.flush();
    const t2 = mk(now, s); t2.setProblem(P); now.v += 20000;
    expect(t2.read(P).activeMs).toBe(60000);
  });
  it('take() returns totals and resets to zero', () => {
    const now = { v: 0 }, t = mk(now, mkStorage());
    t.setProblem(P); now.v += 30000;
    expect(t.take(P).activeMs).toBe(30000);
    expect(t.read(P).activeMs).toBe(0);
    now.v += 5000;
    expect(t.read(P).activeMs).toBe(5000);
  });
  it('keeps separate totals per (site, slug)', () => {
    const now = { v: 0 }, t = mk(now, mkStorage());
    const Q = { site: 'neetcode', slug: 'two-sum' };
    t.setProblem(P); now.v += 10000; t.setProblem(Q); now.v += 7000;
    expect(t.read(P).activeMs).toBe(10000);
    expect(t.read(Q).activeMs).toBe(7000);
  });
  it('a second tab without the lock adds nothing', () => {
    const now = { v: 0 }, s = mkStorage();
    const a = mk(now, s, 'a'), b = mk(now, s, 'b');
    a.setProblem(P); b.setProblem(P);
    for (let i = 0; i < 10; i++) { now.v += 1000; a.tick(); b.tick(); }
    a.flush(); b.flush();
    expect(s.get('timer:leetcode:two-sum').activeMs).toBe(10000);
  });
  it('lock is taken over when stale', () => {
    const now = { v: 0 }, s = mkStorage();
    const a = mk(now, s, 'a'), b = mk(now, s, 'b');
    a.setProblem(P); b.setProblem(P);
    now.v += 1000; a.tick();
    now.v += 20000; b.tick(); // a went away for 20s
    b.flush();
    expect(s.get('timer:leetcode:two-sum').activeMs).toBeGreaterThanOrEqual(20000);
  });
});

describe('problemFromUrl', () => {
  it('accepts any sub-path', () => {
    expect(problemFromUrl('neetcode', '/problems/duplicate-integer/question')).toEqual({ site: 'neetcode', slug: 'duplicate-integer' });
    expect(problemFromUrl('neetcode', '/problems/duplicate-integer/history')?.slug).toBe('duplicate-integer');
    expect(problemFromUrl('leetcode', '/problems/two-sum/description/')?.slug).toBe('two-sum');
    expect(problemFromUrl('leetcode', '/problemset/')).toBeNull();
  });
});
