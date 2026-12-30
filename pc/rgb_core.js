/* ===== RGB CORE START (copied into the RGB pages by pc/sync_common.py) =====
 * rgb_core.js - the long-range mode: R, G and B in any order. The receiver is firmware/DuburiModem/
 * rgb_core.c in JavaScript (that file and rgb_core.h explain how it works; pc/test/rgb_test.js compares
 * the two), plus the sound of a burst, and learning from answers. */
const RGB = (() => {
  const TONES = 12, SLOTS = 52, SUM = 4, WIN = 15, PER = 8, HIST = 416, PERIOD = 832, KEEP = HIST + (SUM - 1) * PERIOD, SURE = 6.5, GUESS = 5.5, LEAD = 1.5;
  const PLACE = Array.from("1202120202021012021021020101201201201212121020202102", Number), ORDERS = ["RGB", "RBG", "GRB", "GBR", "BRG", "BGR"], WHO = ORDERS.map((o) => Array.from(o, (c) => "SRGB".indexOf(c)));
  const SLOT_S = 0.16, BURST_S = SLOTS * SLOT_S, PERIOD_S = 2 * BURST_S;
  const hz = (who, place) => [2825, 5275, 6825][place] + 150 * who;
  /* what plays in slot s: [0 START / 1 R / 2 G / 3 B, place] */
  const slot = (order, s) => [s < 13 ? 0 : "SRGB".indexOf(order[Math.floor(s / 13) - 1]), PLACE[s]];

  /* The sound of one burst; every tone begins and ends softly. */
  function burst(order, fs) {
    const n = Math.round(SLOT_S * fs), out = new Float32Array(n * SLOTS), soft = Math.round(0.005 * fs); let ph = 0;
    for (let s = 0; s < SLOTS; s++) {
      const w = 2 * Math.PI * hz(...slot(order, s)) / fs;
      for (let i = 0; i < n; i++) { ph = (ph + w) % (2 * Math.PI); const e = Math.min(i, n - 1 - i); out[s * n + i] = Math.sin(ph) * (e < soft ? 0.5 - 0.5 * Math.cos(Math.PI * e / soft) : 1); }
    }
    return out;
  }

  class Rx {
    constructor(fs) {
      this.fs = fs; this.dc = -1; this.edge = 0.01 * fs; this.n = 0; this.piece = 0; this.step = 0; this.waiting = -1; this.lastAt = 0; this.last = null; this.out = [];
      const F = () => new Float64Array(TONES); this.hz = Array.from({ length: TONES }, (_, k) => hz(Math.floor(k / 3), k % 3)); this.cos = this.hz.map((f) => Math.cos(2 * Math.PI * f / fs)); this.sin = this.hz.map((f) => Math.sin(2 * Math.PI * f / fs));
      this.s1 = F(); this.s2 = F(); this.re = Array.from({ length: WIN }, F); this.im = Array.from({ length: WIN }, F); this.median = F(); this.level = F().fill(1.4427); this.win = Array.from({ length: WIN }, (_, i) => 0.5 - 0.5 * Math.cos(2 * Math.PI * (i + 1) / 16));
      this.share = new Uint8Array(KEEP * TONES).fill(64);
    }
    /* x: samples in the units of the ESP32's ADC */
    process(x) {
      let at = 0;
      while (at < x.length) {
        const m = Math.min(Math.floor(this.edge) - this.n, x.length - at), v = new Float64Array(m);
        for (let i = 0; i < m; i++) { if (this.dc < 0) this.dc = x[at + i]; this.dc += (x[at + i] - this.dc) / 1024; v[i] = x[at + i] - this.dc; }
        for (let k = 0; k < TONES; k++) { const c = 2 * this.cos[k]; let a = this.s1[k], b = this.s2[k]; for (let i = 0; i < m; i++) { const s = v[i] + c * a - b; b = a; a = s; } this.s1[k] = a; this.s2[k] = b; }
        at += m; this.n += m;
        if (this.n >= Math.floor(this.edge)) { this._piece(); this.edge += 0.01 * this.fs; }
      }
    }
    _piece() {
      const end = this.n - 1, p = this.piece % WIN;
      for (let k = 0; k < TONES; k++) {
        const t = this.hz[k] / this.fs * end, a = 2 * Math.PI * (t - Math.floor(t)), c = Math.cos(a), s = Math.sin(a), x = this.s1[k] - this.s2[k] * this.cos[k], y = this.s2[k] * this.sin[k];
        this.re[p][k] = x * c + y * s; this.im[p][k] = y * c - x * s; this.s1[k] = this.s2[k] = 0;
      }
      this.piece++; if (this.piece & 1 || this.piece < WIN) return;
      const z = new Float64Array(TONES), creep = this.step < 250 ? 1.05 : 1.01, row = this.step % KEEP * TONES;
      for (let k = 0; k < TONES; k++) {
        let x = 0, y = 0; for (let i = 0; i < WIN; i++) { const q = (this.piece + i) % WIN; x += this.win[i] * this.re[q][k]; y += this.win[i] * this.im[q][k]; }
        const e = x * x + y * y + 1e-6; this.median[k] = this.step === 0 ? e : e > this.median[k] ? this.median[k] * creep : this.median[k] / creep; z[k] = this.level[k] = e / this.median[k];
      }
      for (let c = 0; c < 3; c++) { const all = z[c] + z[3 + c] + z[6 + c] + z[9 + c]; for (let w = 0; w < 4; w++) this.share[row + 3 * w + c] = Math.floor(255 * z[3 * w + c] / all + 0.5); }
      this._try(); this.step++;
    }
    _at(burst, s) { const ago = burst * PERIOD + (SLOTS - 1 - s) * PER; return (this.step % KEEP + KEEP - ago) % KEEP * TONES; }
    _try() {
      const sum = new Float64Array(10); let c = { score: -99 };
      for (let k = 1; k <= SUM; k++) {
        for (let s = 0; s < SLOTS; s++) { const a = this._at(k - 1, s) + PLACE[s], p = Math.floor(s / 13); if (!p) sum[0] += this.share[a]; else for (let w = 1; w <= 3; w++) sum[3 * p - 3 + w] += this.share[a + 3 * w]; }
        let one = -1, two = -1, which = 0;
        for (let m = 0; m < 6; m++) { const v = sum[0] + sum[WHO[m][0]] + sum[3 + WHO[m][1]] + sum[6 + WHO[m][2]]; if (v > one) { two = one; one = v; which = m; } else if (v > two) two = v; }
        const n = k * SLOTS, sd = 255 * Math.sqrt(n * 0.0375), score = (one - 63.75 * n) / sd;
        if (score > c.score) c = { order: ORDERS[which], score, lead: (one - two) / sd, clear: (one / (255 * n) - 0.25) / 0.75, bursts: k };
      }
      this._judge(c);
    }
    _cells(c) {
      const out = [];
      for (let p = 0; p < 4; p++) for (let w = 0; w < 4; w++) for (let q = 0; q < 3; q++) { let v = 0, n = 0; for (let s = 13 * p; s < 13 * p + 13; s++) if (PLACE[s] === q) for (let k = 0; k < c.bursts; k++, n++) v += this.share[this._at(k, s) + 3 * w + q]; out.push(Math.floor((v + Math.floor(n / 2)) / n)); }
      return out;                                                  /* 48 numbers: [part][who][place] */
    }
    _judge(c) {
      if (c.score >= GUESS && c.lead >= LEAD && (this.waiting < 0 || c.score > this.best.score)) { this.best = { ...c, cells: this._cells(c) }; this.bestAt = this.step; this.waiting = 0; return; }
      if (this.waiting < 0 || ++this.waiting < (this.best.clear > 0.45 ? 50 : HIST)) return;
      this.waiting = -1; let b = this.best; const l = this.last, dt = this.bestAt - this.lastAt, k = Math.floor((dt + PERIOD / 2) / PERIOD), off = dt - k * PERIOD, same = !!l && (dt < HIST || (k < SUM && Math.abs(off) <= 3));
      b.sure = b.score >= SURE; b.again = same;
      if (same && b.score <= l.score) {
        if (dt >= HIST && b.order === l.order) this.lastAt = this.bestAt;
        if (b.bursts > 1 || dt < HIST || b.order !== l.order) return;
        b = { ...l, again: true };
      }
      this.last = b; this.lastAt = this.bestAt; this.out.push(b);
    }
    pop() { return this.out.shift() || null; }
    levels() { return Array.from(this.level, (v) => 10 * Math.log10(0.6931 * v + 1e-3)); }
  }

  /* ---------- learning ----------
   * A record is { cells, clear, truth }: what was heard in the four parts of a burst, how clear it was, and what
   * the person said was really sent. For each of the 12 tones two things are learned: how much of the sound it
   * gets when it is really being sent, and how much when it is not. A tone that tells the two apart counts a lot,
   * one that does not (blocked, noisy, always too loud) counts little. Records about as clear as the new one
   * (about the same distance) weigh most. A few invented average records keep the start sensible. */
  function weights(records, clear) {
    const W = [];
    for (let w = 0; w < 4; w++) for (let q = 0; q < 3; q++) {
      const on = [6, 6 * 0.5, 6 * (0.25 + 0.03)], off = [18, 18 * 0.17, 18 * (0.0289 + 0.02)];            /* number, sum, sum of squares */
      for (const r of records) {
        const near = Math.exp(-0.5 * ((r.clear - clear) / 0.2) ** 2), who = [0, ...Array.from(r.truth, (c) => "SRGB".indexOf(c))];
        for (let p = 0; p < 4; p++) { const v = r.cells[12 * p + 3 * w + q] / 255, t = who[p] === w ? on : off; t[0] += near; t[1] += near * v; t[2] += near * v * v; }
      }
      const a = on[1] / on[0], b = off[1] / off[0], spread = (on[2] + off[2] - on[1] * a - off[1] * b) / (on[0] + off[0]);
      W.push([Math.max(0, a - b) / Math.max(spread, 0.004), (a + b) / 2]);
    }
    return W;
  }
  /* -> [{ order, p }], the most likely first, from what was heard and what was learned */
  function decide(cells, clear, records) {
    const W = weights(records, clear), v = (p, w) => [0, 1, 2].reduce((t, q) => { const [g, m] = W[3 * w + q]; return t + g * (cells[12 * p + 3 * w + q] / 255 - m); }, 0);
    const s = ORDERS.map((o, i) => WHO[i].reduce((t, w, k) => t + v(k + 1, w), 0)), top = Math.max(...s), e = s.map((x) => Math.exp(x - top)), all = e.reduce((a, b) => a + b, 0);
    return ORDERS.map((order, i) => ({ order, p: e[i] / all })).sort((a, b) => b.p - a.p);
  }
  /* Would the records have been read better with what the others teach? Each one is judged without itself. */
  function check(records) {
    let plain = 0, learned = 0;
    records.forEach((r, i) => { plain += decide(r.cells, r.clear, [])[0].order === r.truth; learned += decide(r.cells, r.clear, records.filter((_, k) => k !== i))[0].order === r.truth; });
    return { n: records.length, plain, learned, use: records.length >= 5 && learned >= plain };
  }
  return { ORDERS, SLOTS, SLOT_S, BURST_S, PERIOD_S, PLACE, SURE, GUESS, hz, slot, burst, Rx, decide, check };
})();
if (typeof module !== "undefined" && module.exports) module.exports = RGB;
/* ===== RGB CORE END ===== */
