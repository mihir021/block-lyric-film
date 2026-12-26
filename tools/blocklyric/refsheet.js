// Study a video that is open in a browser tab (WhatsApp, YouTube, Drive) without downloading it.
// Paste the whole file into the page (javascript tool), then:
//   await __S.load()                     take the video that is playing on the page
//   await __S.sheet(0, .25)              contact sheet over the whole window, from second 0, a picture every .25 s; take a screenshot
//   await __S.sheet(2.2, .0667, 8, 4)    closer look at one change of place: from, step, columns, rows
//   __S.measure('a')                     (do not await; one call may last 45 s) speed, light, colour of every 1/30 s; __S.prog = how far
//   __S.sum('a')                         the numbers; same method as pace.py, so they can be laid beside our films
//   __S.hide()                           puts the page back
window.__S = {
  res: {},
  async load() {
    const v0 = [...document.querySelectorAll('video')].find(v => v.duration > 5 && !v.__mine); v0.pause();
    if (this.v) this.v.remove();
    const v = document.createElement('video'); v.__mine = true; v.muted = true; v.preload = 'auto'; v.src = v0.currentSrc;
    v.style.cssText = 'position:fixed;left:0;top:0;width:2px;height:2px;opacity:.01;z-index:99998'; document.body.appendChild(v); this.v = v;
    await new Promise((r, j) => { v.onloadeddata = r; v.onerror = () => j('this page does not give its video to a second player: use v0 itself'); setTimeout(() => j('timeout'), 20000); });
    return { w: v.videoWidth, h: v.videoHeight, seconds: v.duration };
  },
  seek(t) { const v = this.v; return new Promise(r => { let d = false; const f = () => { if (!d) { d = true; r(); } }; v.onseeked = f; v.currentTime = Math.min(t, v.duration - .01); setTimeout(f, 3000); }); },
  async sheet(t0, step, cols = 8, rows = 4) {
    const W = innerWidth, H = innerHeight; let c = document.getElementById('__c');
    if (!c) { c = document.createElement('canvas'); c.id = '__c'; c.style.cssText = 'position:fixed;left:0;top:0;z-index:99999;background:#000'; document.body.appendChild(c); }
    c.width = W; c.height = H; c.style.display = 'block'; const g = c.getContext('2d'); g.fillRect(0, 0, W, H);
    const a = this.v.videoWidth / this.v.videoHeight; let th = Math.floor(H / rows), tw = Math.floor(th * a); if (tw * cols > W) { tw = Math.floor(W / cols); th = Math.floor(tw / a); }
    let n = 0;
    for (let r = 0; r < rows; r++) for (let k = 0; k < cols; k++) {
      const t = t0 + step * (r * cols + k); if (t >= this.v.duration) break;
      await this.seek(t); g.drawImage(this.v, k * tw, r * th, tw - 2, th - 2);
      g.font = 'bold 14px sans-serif'; g.fillStyle = '#000'; g.fillRect(k * tw, r * th, 44, 17); g.fillStyle = '#ff0'; g.fillText(t.toFixed(2), k * tw + 3, r * th + 13); n++;
    }
    return { n, tw, th };
  },
  hide() { const c = document.getElementById('__c'); if (c) c.style.display = 'none'; },
  async measure(name, step = 1 / 30) {
    const N = 144, R = 10, B = 16, c = document.createElement('canvas'); c.width = c.height = N; const g = c.getContext('2d', { willReadFrequently: true });
    let p = null; const out = [];
    for (let t = step / 2; t < this.v.duration; t += step) {
      await this.seek(t); g.drawImage(this.v, 0, 0, N, N);
      const a = g.getImageData(0, 0, N, N).data, y = new Float32Array(N * N); let L = 0, S = 0, df = null, mv = null;
      for (let i = 0, j = 0; i < a.length; i += 4, j++) { y[j] = .299 * a[i] + .587 * a[i + 1] + .114 * a[i + 2]; L += y[j]; const M = Math.max(a[i], a[i + 1], a[i + 2]), m = Math.min(a[i], a[i + 1], a[i + 2]); S += M ? 255 * (M - m) / M : 0; }
      if (p) {
        let s = 0; for (let i = 0; i < y.length; i++) s += Math.abs(y[i] - p[i]); df = s / y.length; const V = [];
        for (let by = R; by + B <= N - R; by += 18) for (let bx = R; bx + B <= N - R; bx += 18) {
          let mi = 1e9, ma = -1; for (let q = 0; q < B; q += 3) for (let w = 0; w < B; w += 3) { const z = y[(by + q) * N + bx + w]; mi = Math.min(mi, z); ma = Math.max(ma, z); }
          if (ma - mi < 14) continue; let best = 1e9, vx = 0, vy = 0;
          for (let dy = -R; dy <= R; dy++) for (let dx = -R; dx <= R; dx++) { let e = (dx * dx + dy * dy) * .05; for (let q = 0; q < B && e < best; q += 2) for (let w = 0; w < B; w += 2) e += Math.abs(y[(by + q) * N + bx + w] - p[(by + q + dy) * N + bx + w + dx]); if (e < best) { best = e; vx = dx; vy = dy; } }
          V.push(Math.hypot(vx, vy));
        }
        mv = V.length ? 100 * V.reduce((a, b) => a + b, 0) / V.length / N : null;
      }
      out.push([t, L / y.length, S / y.length, df, mv]); p = y; this.prog = t;
    }
    this.res[name] = out; return out.length;
  },
  sum(name) {
    const o = this.res[name], ok = a => a.filter(x => x != null), md = a => ok(a).sort((x, y) => x - y)[ok(a).length >> 1], mn = a => ok(a).reduce((x, y) => x + y, 0) / ok(a).length;
    const sec = []; for (let s = 0; s < o[o.length - 1][0]; s++) { const q = o.filter(r => r[0] >= s && r[0] < s + 1); sec.push(s + ':' + mn(q.map(r => r[4])).toFixed(1) + '/' + mn(q.map(r => r[1])).toFixed(0)); }
    return { pictures: o.length, speed_median: +md(o.map(r => r[4])).toFixed(2), speed_mean: +mn(o.map(r => r[4])).toFixed(2), first3s: +mn(o.filter(r => r[0] < 3).map(r => r[4])).toFixed(2), light: Math.round(mn(o.map(r => r[1]))), colour: Math.round(mn(o.map(r => r[2]))), 'second:speed/light': sec.join(' ') };
  }
};
'ready'
