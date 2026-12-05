// Network hooks installed on the page's own window.
export function hookFetch(win, cb) {
  const orig = win.fetch;
  if (!orig) return;
  win.fetch = async function (input, init) {
    const res = await orig.apply(this, arguments);
    try {
      const url = typeof input === 'string' ? input : input.url;
      res.clone().json().then((j) => cb(url, j), () => {});
    } catch (e) { /* never break the site */ }
    return res;
  };
}

export function hookXhr(win, cb) {
  const X = win.XMLHttpRequest;
  if (!X) return;
  const open = X.prototype.open, send = X.prototype.send;
  X.prototype.open = function (method, url) { this.__trk = { url: String(url) }; return open.apply(this, arguments); };
  X.prototype.send = function (body) {
    if (this.__trk) {
      this.__trk.body = body;
      this.addEventListener('loadend', () => {
        try {
          let req = null, res = null;
          try { req = typeof body === 'string' ? JSON.parse(body) : null; } catch (e) { /* not json */ }
          try { res = JSON.parse(this.responseText); } catch (e) { return; }
          cb(this.__trk.url, req, res);
        } catch (e) { /* ignore */ }
      });
    }
    return send.apply(this, arguments);
  };
}
