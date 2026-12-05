import { LOCK_STALE_MS } from './constants.js';

export function problemFromUrl(site, pathname) {
  const m = /^\/problems\/([^/?#]+)/.exec(pathname);
  return m ? { site, slug: m[1] } : null;
}

// Active-time timer. Pure logic: clock, storage and visibility are injected.
// Counts time only while the document is visible, a problem page is open and this tab holds the lock.
export class Timer {
  constructor({ clock, storage, tabId, visible = true }) {
    this.clock = clock; this.storage = storage; this.tabId = tabId;
    this.visible = visible; this.problem = null; this.last = clock(); this.pending = 0;
  }
  _key(p) { return `timer:${p.site}:${p.slug}`; }
  _lockKey(p) { return `lock:${p.site}:${p.slug}`; }

  _holdsLock(p) {
    const now = this.clock();
    const l = this.storage.get(this._lockKey(p), null);
    if (!l || l.tab === this.tabId || now - l.ts > LOCK_STALE_MS) {
      this.storage.set(this._lockKey(p), { tab: this.tabId, ts: now });
      return true;
    }
    return false;
  }

  // Add the time elapsed since the last call, if the state during it was "active".
  tick() {
    const now = this.clock();
    const p = this.problem;
    if (p && this.visible && this._holdsLock(p)) this.pending += now - this.last;
    this.last = now;
  }

  setVisible(v) { this.tick(); this.visible = v; this.flush(); }

  setProblem(p) {
    this.tick(); this.flush();
    if (this.problem && (!p || p.site !== this.problem.site || p.slug !== this.problem.slug)) {
      const l = this.storage.get(this._lockKey(this.problem), null);
      if (l && l.tab === this.tabId) this.storage.set(this._lockKey(this.problem), null);
    }
    this.problem = p;
    if (p) {
      const rec = this.storage.get(this._key(p), null);
      if (!rec) this.storage.set(this._key(p), { activeMs: 0, firstSeenAt: new Date(this.clock()).toISOString() });
    }
  }

  flush() {
    const p = this.problem;
    if (!p || !this.pending) return;
    const rec = this.storage.get(this._key(p), null) || { activeMs: 0, firstSeenAt: new Date(this.clock()).toISOString() };
    rec.activeMs += this.pending; this.pending = 0;
    this.storage.set(this._key(p), rec);
  }

  // Read the problem's totals (including unflushed time).
  read(p) {
    this.tick(); this.flush();
    return this.storage.get(this._key(p), null) || { activeMs: 0, firstSeenAt: new Date(this.clock()).toISOString() };
  }

  // Read totals then reset to zero (called when a solve is accepted).
  take(p) {
    const rec = this.read(p);
    this.storage.set(this._key(p), { activeMs: 0, firstSeenAt: new Date(this.clock()).toISOString() });
    return rec;
  }
}
