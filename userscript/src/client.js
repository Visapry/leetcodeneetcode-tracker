// Sends solves to the backend; failed sends are queued and retried oldest-first.
export function createSender({ post, storage, onResult = () => {} }) {
  const getQ = () => storage.get('queue', []);
  const setQ = (q) => storage.set('queue', q);

  async function attempt(payload) {
    let res;
    try { res = await post(payload); } catch (e) { return { ok: false, retry: true, error: String(e) }; }
    if (res.status === 200 || res.status === 201) return { ok: true, status: res.status, body: res.body };
    // 422: the payload will never be accepted, drop it. Anything else (network, 5xx, 401) is retried.
    return { ok: false, retry: res.status !== 422, status: res.status, error: res.error || `HTTP ${res.status}` };
  }

  async function send(payload) {
    const r = await attempt(payload);
    if (!r.ok && r.retry) setQ([...getQ(), payload]);
    onResult(payload, r);
    return r;
  }

  let flushing = false;
  async function flushQueue() {
    if (flushing) return 0;
    flushing = true; let sent = 0;
    try {
      for (;;) {
        const q = getQ();
        if (!q.length) break;
        const r = await attempt(q[0]);
        if (!r.ok && r.retry) break;
        setQ(getQ().slice(1)); sent++;
        onResult(q[0], r);
      }
    } finally { flushing = false; }
    return sent;
  }
  return { send, flushQueue };
}
