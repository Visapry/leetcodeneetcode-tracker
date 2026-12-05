import { describe, it, expect } from 'vitest';
import { createSender } from '../src/client.js';

const store = () => { const m = new Map(); return { get: (k, d) => (m.has(k) ? m.get(k) : d), set: (k, v) => m.set(k, v) }; };

describe('queue', () => {
  it('failed POST is queued and sent once on retry, oldest first', async () => {
    let up = false; const delivered = [];
    const post = async (p) => { if (!up) return { status: 0, error: 'down' }; delivered.push(p.submission_id); return { status: 201 }; };
    const s = createSender({ post, storage: store() });
    await s.send({ submission_id: '1' }); await s.send({ submission_id: '2' });
    expect(delivered).toEqual([]);
    expect(await s.flushQueue()).toBe(0);
    up = true;
    expect(await s.flushQueue()).toBe(2);
    expect(await s.flushQueue()).toBe(0);
    expect(delivered).toEqual(['1', '2']);
  });
  it('success is not queued; 422 is dropped; 401 is kept', async () => {
    const st = store(); let code = 201;
    const s = createSender({ post: async () => ({ status: code }), storage: st });
    await s.send({ submission_id: 'a' }); expect(st.get('queue', [])).toEqual([]);
    code = 422; await s.send({ submission_id: 'b' }); expect(st.get('queue', [])).toEqual([]);
    code = 401; await s.send({ submission_id: 'c' }); expect(st.get('queue', [])).toHaveLength(1);
  });
});
